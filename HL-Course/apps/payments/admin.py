
import logging

from django.contrib import admin, messages
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils import timezone
from django.utils.html import format_html

from apps.courses.phan_lop import assign_enrollment_to_class
from .models import Payment


logger = logging.getLogger(__name__)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    # ==========================================
    # DANH SÁCH THANH TOÁN
    # ==========================================

    list_display = (
        "student",
        "course",
        "amount",
        "status_badge",
        "payment_proof_preview",
        "created_date",
        "paid_date",
        "approve_link",
    )

    list_filter = (
        "status",
        "course",
    )

    search_fields = (
        "student__username",
        "student__email",
        "course__title",
    )

    # Không cho chỉnh sửa trực tiếp trạng thái
    # thanh toán trong trang chi tiết.
    readonly_fields = (
        "payment_proof_image",
        "status",
        "paid_at",
        "rejection_reason",
        "rejected_at",
        "approve_link",
        "created_date",
        "paid_date",
    )

    actions = (
        "confirm_verified_payments",
    )

    change_list_template = "admin/payments/payment/change_list.html"
    list_select_related = ("student", "course", "enrollment")

    def has_approval_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_staff
            and (request.user.is_superuser or request.user.role == "admin")
            and self.has_change_permission(request)
        )

    @admin.display(description="Trạng thái", ordering="status")
    def status_badge(self, obj):
        if obj.status == Payment.Status.PENDING and obj.payment_proof:
            return format_html('<strong class="hl-awaiting-badge" style="color:#b91c1c">🔴 CHỜ DUYỆT</strong>')
        if obj.status == Payment.Status.PENDING:
            return format_html('<span style="color:#b45309">Chưa gửi biên lai</span>')
        if obj.status == Payment.Status.REJECTED:
            return format_html('<strong style="color:#b91c1c">✗ Bị từ chối</strong>')
        if obj.status == Payment.Status.PAID:
            return format_html('<strong style="color:#15803d">✓ Đã duyệt</strong>')
        return obj.get_status_display()

    @admin.display(description="Ngày đăng ký", ordering="created_at")
    def created_date(self, obj):
        return timezone.localtime(obj.created_at).strftime("%d/%m/%Y %H:%M") if obj.created_at else "—"

    @admin.display(description="Ngày duyệt", ordering="paid_at")
    def paid_date(self, obj):
        return timezone.localtime(obj.paid_at).strftime("%d/%m/%Y %H:%M") if obj.paid_at else "—"

    @admin.display(description="Duyệt thủ công")
    def approve_link(self, obj):
        if not obj or not obj.pk:
            return "—"
        if obj.status != Payment.Status.PENDING or not obj.payment_proof:
            return "—"
        url = reverse("admin:payments_payment_approve", args=[obj.pk])
        return format_html(
            '<a class="button" style="background:#b91c1c;color:white;padding:7px 12px;'
            'border-radius:6px;display:inline-block" href="{}">Duyệt thanh toán</a>', url
        )

    def get_urls(self):
        custom = [path(
            "<int:payment_id>/approve/",
            self.admin_site.admin_view(self.approve_payment_view),
            name="payments_payment_approve",
        )]
        return custom + super().get_urls()

    def approve_payment_view(self, request, payment_id):
        if not self.has_approval_permission(request):
            raise PermissionDenied("Bạn không có quyền duyệt thanh toán.")
        payment = get_object_or_404(
            Payment.objects.select_related("student", "course"), pk=payment_id
        )
        if request.method == "POST":
            if request.POST.get("decision") == "reject":
                rejected, reason = self._reject_one(payment_id, request.POST.get("rejection_reason", ""))
                self.message_user(request, "Đã từ chối thanh toán; học viên có thể gửi lại biên lai." if rejected else reason,
                                  messages.SUCCESS if rejected else messages.ERROR)
                if rejected:
                    return redirect("admin:payments_payment_changelist")
            elif request.POST.get("verified_bank") != "yes":
                self.message_user(request, "Bạn phải xác nhận đã đối soát giao dịch ngân hàng.", messages.ERROR)
            else:
                confirmed, reason = self._approve_one(payment_id)
                self.message_user(
                    request,
                    "Đã duyệt thanh toán và phân lớp thành công." if confirmed else reason,
                    messages.SUCCESS if confirmed else messages.ERROR,
                )
                if confirmed:
                    return redirect("admin:payments_payment_changelist")
        return render(request, "admin/payments/payment/approve.html", {
            **self.admin_site.each_context(request),
            "title": "Duyệt thanh toán thủ công",
            "payment": payment,
            "opts": self.model._meta,
        })

    def _reject_one(self, payment_id, reason):
        reason = (reason or "").strip()
        if not reason:
            return False, "Vui lòng nhập lý do từ chối."
        if len(reason) > 2000:
            return False, "Lý do từ chối không được vượt quá 2000 ký tự."
        with transaction.atomic():
            payment = Payment.objects.select_for_update().select_related("student", "course").get(pk=payment_id)
            if payment.status != Payment.Status.PENDING or not payment.payment_proof:
                return False, "Chỉ từ chối thanh toán đang chờ duyệt và đã có biên lai."
            payment.status = Payment.Status.REJECTED
            payment.rejection_reason = reason
            payment.rejected_at = timezone.now()
            payment.save(update_fields=["status", "rejection_reason", "rejected_at"])
            from apps.notifications.models import Notification
            student_id, course_name = payment.student_id, payment.course.title
            transaction.on_commit(lambda: Notification.objects.create(
                recipient_id=student_id, title="Thanh toán bị từ chối - cần gửi lại biên lai",
                message=f"Khóa {course_name}: {reason}. Bạn có thể gửi lại biên lai trên trang thanh toán.",
            ))
        return True, ""

    def _approve_one(self, payment_id):
        try:
            with transaction.atomic():
                payment = (Payment.objects.select_for_update()
                           .select_related("enrollment", "course", "student")
                           .get(pk=payment_id))
                if payment.status != Payment.Status.PENDING:
                    return False, "Giao dịch đã được xử lý."
                if not payment.payment_proof:
                    return False, "Giao dịch chưa có biên lai để kiểm tra."
                payment.status = Payment.Status.PAID
                payment.paid_at = timezone.now()
                payment.rejection_reason = ""
                payment.rejected_at = None
                payment.save(update_fields=["status", "paid_at", "rejection_reason", "rejected_at"])
                group = assign_enrollment_to_class(payment.enrollment)
                if group is None:
                    raise ValueError("Không thể phân lớp; đã hoàn tác duyệt thanh toán.")
                from apps.notifications.models import Notification
                student_id = payment.student_id
                course_name = payment.course.title
                group_name = group.name
                transaction.on_commit(lambda: Notification.objects.create(
                    recipient_id=student_id,
                    title="Thanh toán đã được duyệt",
                    message=f"Khóa {course_name} đã được xác nhận thanh toán. Bạn được phân vào {group_name}.",
                ))
            return True, ""
        except Exception:
            logger.exception("Lỗi duyệt giao dịch %s", payment_id)
            return False, "Không thể duyệt giao dịch hoặc phân lớp. Kiểm tra log máy chủ."

    # ==========================================
    # XÁC NHẬN THANH TOÁN VÀ PHÂN LỚP
    # ==========================================

    @admin.action(
        description="Xác nhận giao dịch đã đối soát với ngân hàng"
    )
    def confirm_verified_payments(self, request, queryset):

        if not self.has_approval_permission(request):
            self.message_user(request, "Không có quyền duyệt thanh toán.", messages.ERROR)
            return
        confirmed = 0
        failed = 0
        for payment_id in queryset.values_list("pk", flat=True):
            ok, reason = self._approve_one(payment_id)
            if ok:
                confirmed += 1
            else:
                failed += 1
        if confirmed:
            self.message_user(request, f"Đã duyệt {confirmed} giao dịch.", messages.SUCCESS)
        if failed:
            self.message_user(request, f"Bỏ qua/không thể duyệt {failed} giao dịch.", messages.WARNING)

    # ==========================================
    # HIỂN THỊ ẢNH BIÊN LAI TRONG DANH SÁCH
    # ==========================================

    @admin.display(description="Ảnh xác nhận")
    def payment_proof_preview(self, obj):

        if not obj.payment_proof:
            return "Chưa có ảnh"

        return format_html(
            '<img src="{}" '
            'style="width:100px;'
            'height:100px;'
            'object-fit:cover;'
            'border-radius:8px;" />',
            obj.payment_proof.url,
        )

    # ==========================================
    # HIỂN THỊ ẢNH BIÊN LAI TRONG CHI TIẾT
    # ==========================================

    @admin.display(
        description="Ảnh xác nhận chuyển khoản"
    )
    def payment_proof_image(self, obj):

        if not obj.payment_proof:
            return "Chưa có ảnh xác nhận chuyển khoản"

        return format_html(
            '<img src="{}" '
            'style="max-width:420px;'
            'max-height:420px;'
            'border-radius:10px;'
            'border:1px solid #ddd;" />',
            obj.payment_proof.url,
        )
