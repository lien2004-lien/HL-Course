import logging

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from apps.courses.phan_lop import assign_enrollment_to_class
from .models import Payment


logger = logging.getLogger(__name__)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    # ==========================================
    # 1. DANH SÁCH THANH TOÁN
    # ==========================================

    list_display = (
        "student",
        "course",
        "so_tien_hien_thi",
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

    list_select_related = (
        "student",
        "course",
        "enrollment",
    )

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

    # Không cho duyệt hàng loạt khi chưa đối soát
    # từng giao dịch
    actions = None

    change_list_template = (
        "admin/payments/payment/change_list.html"
    )

    # ==========================================
    # 2. LỌC GIAO DỊCH THANH TOÁN
    # ==========================================

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        # Chỉ hiển thị giao dịch đã gửi biên lai
        # hoặc đã thanh toán thành công.
        #
        # Giao dịch mới đăng ký khóa học nhưng
        # chưa gửi biên lai sẽ không xuất hiện.

        return queryset.filter(
            (
                Q(payment_proof__isnull=False)
                & ~Q(payment_proof="")
            )
            | Q(status=Payment.Status.PAID)
        )

    # ==========================================
    # 3. KIỂM TRA QUYỀN ADMIN
    # ==========================================

    def has_approval_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_staff
            and (
                request.user.is_superuser
                or getattr(request.user, "role", None) == "admin"
            )
            and self.has_change_permission(request)
        )

    # ==========================================
    # 4. HIỂN THỊ TRẠNG THÁI THANH TOÁN
    # ==========================================

    @admin.display(
        description="Trạng thái",
        ordering="status",
    )
    def status_badge(self, obj):

        if obj.status == Payment.Status.PENDING:

            if obj.payment_proof:
                return format_html(
                    '<strong style="color:#b91c1c">'
                    '🔴 CHỜ DUYỆT'
                    '</strong>'
                )

            return format_html(
                '<span style="color:#b45309">'
                'Chưa gửi biên lai'
                '</span>'
            )

        if obj.status == Payment.Status.PAID:
            return format_html(
                '<strong style="color:#15803d">'
                '✓ Đã duyệt'
                '</strong>'
            )

        if obj.status == Payment.Status.REJECTED:
            return format_html(
                '<strong style="color:#dc2626">'
                '✕ Đã từ chối'
                '</strong>'
            )

        if obj.status == Payment.Status.CANCELLED:
            return format_html(
                '<span style="color:#6b7280">'
                'Đã hủy'
                '</span>'
            )

        return obj.get_status_display()

    # ==========================================
    # 5. HIỂN THỊ NGÀY TẠO
    # ==========================================

    @admin.display(
        description="Ngày đăng ký",
        ordering="created_at",
    )
    def created_date(self, obj):

        if not obj.created_at:
            return "—"

        return timezone.localtime(
            obj.created_at
        ).strftime("%d/%m/%Y %H:%M")

    # ==========================================
    # 6. HIỂN THỊ NGÀY DUYỆT
    # ==========================================

    @admin.display(
        description="Ngày duyệt",
        ordering="paid_at",
    )
    def paid_date(self, obj):

        if not obj.paid_at:
            return "—"

        return timezone.localtime(
            obj.paid_at
        ).strftime("%d/%m/%Y %H:%M")

    # ==========================================
    # 7. NÚT XỬ LÝ THANH TOÁN
    # ==========================================

    @admin.display(description="Xử lý thanh toán")
    def approve_link(self, obj):

        if not obj or not obj.pk:
            return "—"

        if obj.status == Payment.Status.PAID:
            return "Đã duyệt"

        if obj.status == Payment.Status.REJECTED:
            return "Chờ học viên nộp lại"

        if obj.status == Payment.Status.CANCELLED:
            return "Đã hủy"

        if not obj.payment_proof:
            return "Chưa có biên lai"

        if obj.status != Payment.Status.PENDING:
            return "—"

        url = reverse(
            "admin:payments_payment_approve",
            args=[obj.pk],
        )

        return format_html(
            '<a class="button" '
            'style="background:#2563eb;'
            'color:white;'
            'padding:8px 14px;'
            'border-radius:6px;'
            'display:inline-block;" '
            'href="{}">'
            'Duyệt / Từ chối'
            '</a>',
            url,
        )

    # ==========================================
    # 8. URL XỬ LÝ THANH TOÁN
    # ==========================================

    def get_urls(self):

        custom_urls = [
            path(
                "<int:payment_id>/approve/",
                self.admin_site.admin_view(
                    self.approve_payment_view
                ),
                name="payments_payment_approve",
            ),
        ]

        return custom_urls + super().get_urls()

    # ==========================================
    # 9. TRANG DUYỆT / TỪ CHỐI THANH TOÁN
    # ==========================================

    def approve_payment_view(self, request, payment_id):

        if not self.has_approval_permission(request):
            raise PermissionDenied(
                "Bạn không có quyền xử lý thanh toán."
            )

        payment = get_object_or_404(
            Payment.objects.select_related(
                "student",
                "course",
                "enrollment",
            ),
            pk=payment_id,
        )

        # Không cho mở trang xử lý giao dịch
        # chưa gửi biên lai.
        if (
            not payment.payment_proof
            and payment.status != Payment.Status.PAID
        ):
            self.message_user(
                request,
                "Học viên chưa gửi biên lai thanh toán.",
                messages.WARNING,
            )

            return redirect(
                "admin:payments_payment_changelist"
            )

        if request.method == "POST":

            action = request.POST.get("action")

            # ----------------------------------
            # ADMIN DUYỆT THANH TOÁN
            # ----------------------------------

            if action == "approve":

                verified_bank = request.POST.get(
                    "verified_bank"
                )

                if verified_bank != "yes":

                    self.message_user(
                        request,
                        "Bạn phải xác nhận đã kiểm tra "
                        "và nhận đủ tiền trên tài khoản ngân hàng.",
                        messages.ERROR,
                    )

                else:

                    confirmed, reason = self._approve_one(
                        payment_id
                    )

                    if confirmed:

                        self.message_user(
                            request,
                            "Đã duyệt thanh toán "
                            "và phân lớp thành công.",
                            messages.SUCCESS,
                        )

                        return redirect(
                            "admin:payments_payment_changelist"
                        )

                    self.message_user(
                        request,
                        reason,
                        messages.ERROR,
                    )

            # ----------------------------------
            # ADMIN TỪ CHỐI THANH TOÁN
            # ----------------------------------

            elif action == "reject":

                rejection_reason = request.POST.get(
                    "rejection_reason",
                    "",
                ).strip()

                if not rejection_reason:

                    self.message_user(
                        request,
                        "Vui lòng nhập lý do từ chối "
                        "thanh toán.",
                        messages.ERROR,
                    )

                else:

                    rejected, reason = self._reject_one(
                        payment_id,
                        rejection_reason,
                    )

                    if rejected:

                        self.message_user(
                            request,
                            "Đã từ chối thanh toán. "
                            "Học viên có thể gửi lại biên lai.",
                            messages.SUCCESS,
                        )

                        return redirect(
                            "admin:payments_payment_changelist"
                        )

                    self.message_user(
                        request,
                        reason,
                        messages.ERROR,
                    )

            else:

                self.message_user(
                    request,
                    "Thao tác không hợp lệ.",
                    messages.ERROR,
                )

        payment.refresh_from_db()

        return render(
            request,
            "admin/payments/payment/approve.html",
            {
                **self.admin_site.each_context(request),
                "title": "Duyệt / Từ chối thanh toán",
                "payment": payment,
                "opts": self.model._meta,
            },
        )

    # ==========================================
    # 10. HÀM DUYỆT THANH TOÁN
    # ==========================================

    def _approve_one(self, payment_id):

        try:

            with transaction.atomic():

                payment = (
                    Payment.objects
                    .select_for_update()
                    .select_related(
                        "enrollment",
                        "course",
                        "student",
                    )
                    .get(pk=payment_id)
                )

                # Chỉ duyệt thanh toán đang chờ
                if payment.status != Payment.Status.PENDING:
                    return (
                        False,
                        "Giao dịch không ở trạng thái chờ duyệt.",
                    )

                # Phải có ảnh biên lai
                if not payment.payment_proof:
                    return (
                        False,
                        "Giao dịch chưa có ảnh biên lai.",
                    )

                # Cập nhật trạng thái đã thanh toán
                payment.status = Payment.Status.PAID
                payment.paid_at = timezone.now()

                # Xóa thông tin từ chối cũ nếu có
                payment.rejection_reason = ""
                payment.rejected_at = None

                payment.save(
                    update_fields=[
                        "status",
                        "paid_at",
                        "rejection_reason",
                        "rejected_at",
                    ]
                )

                # Phân lớp tự động sau khi duyệt
                group = assign_enrollment_to_class(
                    payment.enrollment
                )

                if group is None:
                    raise ValueError(
                        "Không thể phân lớp. "
                        "Đã hoàn tác duyệt thanh toán."
                    )

                # Thông báo cho học viên
                from apps.notifications.models import Notification

                student_id = payment.student_id
                course_name = payment.course.title
                group_name = group.name

                transaction.on_commit(
                    lambda: Notification.objects.create(
                        recipient_id=student_id,
                        title="Thanh toán đã được duyệt",
                        message=(
                            f"Khóa học {course_name} "
                            f"đã được xác nhận thanh toán. "
                            f"Bạn được phân vào lớp {group_name}."
                        ),
                    )
                )

            return True, ""

        except Payment.DoesNotExist:

            return (
                False,
                "Không tìm thấy giao dịch thanh toán.",
            )

        except Exception:

            logger.exception(
                "Lỗi duyệt giao dịch %s",
                payment_id,
            )

            return (
                False,
                "Không thể duyệt giao dịch hoặc phân lớp. "
                "Kiểm tra log máy chủ.",
            )

    # ==========================================
    # 11. HÀM TỪ CHỐI THANH TOÁN
    # ==========================================

    def _reject_one(self, payment_id, rejection_reason):

        rejection_reason = rejection_reason.strip()

        if not rejection_reason:
            return (
                False,
                "Lý do từ chối không được để trống.",
            )

        try:

            with transaction.atomic():

                payment = (
                    Payment.objects
                    .select_for_update()
                    .select_related(
                        "student",
                        "course",
                        "enrollment",
                    )
                    .get(pk=payment_id)
                )

                # Chỉ từ chối thanh toán đang chờ duyệt
                if payment.status != Payment.Status.PENDING:
                    return (
                        False,
                        "Giao dịch không còn ở trạng thái chờ duyệt.",
                    )

                if not payment.payment_proof:
                    return (
                        False,
                        "Giao dịch chưa có ảnh biên lai.",
                    )

                # Cập nhật trạng thái từ chối
                payment.status = Payment.Status.REJECTED

                payment.rejection_reason = (
                    rejection_reason
                )

                payment.rejected_at = timezone.now()

                payment.save(
                    update_fields=[
                        "status",
                        "rejection_reason",
                        "rejected_at",
                    ]
                )

                # Gửi thông báo cho học viên
                from apps.notifications.models import Notification

                student_id = payment.student_id
                course_name = payment.course.title
                reason_text = rejection_reason

                transaction.on_commit(
                    lambda: Notification.objects.create(
                        recipient_id=student_id,
                        title="Thanh toán bị từ chối",
                        message=(
                            f"Thanh toán khóa học {course_name} "
                            f"đã bị từ chối. "
                            f"Lý do: {reason_text}. "
                            "Vui lòng kiểm tra và gửi lại biên lai."
                        ),
                    )
                )

            return True, ""

        except Payment.DoesNotExist:

            return (
                False,
                "Không tìm thấy giao dịch thanh toán.",
            )

        except Exception:

            logger.exception(
                "Lỗi từ chối giao dịch %s",
                payment_id,
            )

            return (
                False,
                "Không thể từ chối thanh toán. "
                "Vui lòng kiểm tra log máy chủ.",
            )

    # ==========================================
    # 12. HIỂN THỊ ẢNH BIÊN LAI TRONG DANH SÁCH
    # ==========================================

    @admin.display(description="Ảnh xác nhận")
    def payment_proof_preview(self, obj):

        if not obj.payment_proof:
            return "Chưa có ảnh"

        return format_html(
            '<a href="{}" target="_blank">'
            '<img src="{}" '
            'style="width:100px;'
            'height:100px;'
            'object-fit:cover;'
            'border-radius:8px;" />'
            '</a>',
            obj.payment_proof.url,
            obj.payment_proof.url,
        )

    # ==========================================
    # 13. HIỂN THỊ ẢNH BIÊN LAI TRONG CHI TIẾT
    # ==========================================

    @admin.display(
        description="Ảnh xác nhận chuyển khoản"
    )
    def payment_proof_image(self, obj):

        if not obj.payment_proof:
            return "Chưa có ảnh xác nhận chuyển khoản"

        return format_html(
            '<a href="{}" target="_blank">'
            '<img src="{}" '
            'style="max-width:420px;'
            'max-height:420px;'
            'border-radius:10px;'
            'border:1px solid #ddd;" />'
            '</a>',
            obj.payment_proof.url,
            obj.payment_proof.url,
        )

    # ==========================================
    # 14. HIỂN THỊ SỐ TIỀN THEO ĐỊNH DẠNG VIỆT NAM
    # ==========================================

    @admin.display(
        description="Số tiền",
        ordering="amount",
    )
    def so_tien_hien_thi(self, obj):

        if obj.amount is None:
            return "—"

        return f"{obj.amount:,.0f}".replace(",", ".")