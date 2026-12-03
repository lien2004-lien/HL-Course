
import logging

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import Payment, SepayTransaction
from .ma_thanh_toan import extract_payment_id
from .xu_ly_thanh_toan import (
    xac_nhan_thanh_toan,
    co_quyen_doi_soat,
    doi_soat_giao_dich_sepay,
)


logger = logging.getLogger(__name__)


# ==========================================
# 1. QUẢN LÝ THANH TOÁN KHÓA HỌC
# ==========================================

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "course",
        "so_tien_hien_thi",
        "status_badge",
        "payment_method_display",
        "payment_proof_preview",
        "created_date",
        "paid_date",
        "approve_link",
    )

    list_filter = (
        "status",
        "payment_method",
        "course",
    )

    search_fields = (
        "student__username",
        "student__email",
        "course__title",
        "sepay_transaction__reference_code",
        "sepay_transaction__transfer_content",
    )

    list_select_related = (
        "student",
        "course",
        "enrollment",
        "sepay_transaction",
    )

    readonly_fields = (
        "payment_proof_image",
        "status",
        "payment_method",
        "sepay_transaction",
        "paid_at",
        "rejection_reason",
        "rejected_at",
        "approve_link",
        "created_date",
        "paid_date",
    )

    actions = None

    change_list_template = (
        "admin/payments/payment/change_list.html"
    )

    # ======================================
    # 1.1. LỌC GIAO DỊCH THANH TOÁN
    # ======================================

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        return queryset.filter(
            (
                Q(payment_proof__isnull=False)
                & ~Q(payment_proof="")
            )
            | Q(status=Payment.Status.PAID)
            | Q(sepay_transaction__isnull=False)
        )

    # ======================================
    # 1.2. KIỂM TRA QUYỀN ADMIN
    # ======================================

    def has_approval_permission(self, request):

        return (
            request.user.is_active
            and request.user.is_staff
            and (
                request.user.is_superuser
                or getattr(
                    request.user,
                    "role",
                    None,
                ) == "admin"
            )
            and self.has_change_permission(request)
        )

    # ======================================
    # 1.3. BẢO VỆ THÔNG TIN THANH TOÁN
    # ======================================

    def get_readonly_fields(self, request, obj=None):

        readonly_fields = list(
            super().get_readonly_fields(
                request,
                obj,
            )
        )

        if obj and obj.status == Payment.Status.PAID:

            readonly_fields.extend([
                "student",
                "course",
                "enrollment",
                "amount",
                "payment_proof",
            ])

        return tuple(readonly_fields)

    # ======================================
    # 1.4. HIỂN THỊ TRẠNG THÁI
    # ======================================

    @admin.display(
        description="Trạng thái",
        ordering="status",
    )
    def status_badge(self, obj):

        if obj.status == Payment.Status.PENDING:

            if obj.payment_proof:

                return format_html(
                    '<strong style="color:#b91c1c">'
                    '{}'
                    '</strong>',
                    "🔴 CHỜ DUYỆT",
                )

            return format_html(
                '<span style="color:#b45309">'
                '{}'
                '</span>',
                "Chưa gửi biên lai",
            )

        if obj.status == Payment.Status.PAID:

            return format_html(
                '<strong style="color:#15803d">'
                '{}'
                '</strong>',
                "✓ Đã duyệt",
            )

        if obj.status == Payment.Status.REJECTED:

            return format_html(
                '<strong style="color:#dc2626">'
                '{}'
                '</strong>',
                "✕ Đã từ chối",
            )

        if obj.status == Payment.Status.CANCELLED:

            return format_html(
                '<span style="color:#6b7280">'
                '{}'
                '</span>',
                "Đã hủy",
            )

        return obj.get_status_display()

    # ======================================
    # 1.5. PHƯƠNG THỨC XÁC NHẬN
    # ======================================

    @admin.display(
        description="Phương thức xác nhận",
        ordering="payment_method",
    )
    def payment_method_display(self, obj):

        if (
            obj.payment_method
            == Payment.PaymentMethod.SEPAY
        ):

            return format_html(
                '<strong style="color:#15803d">'
                '{}'
                '</strong>',
                "⚡ SePay tự động",
            )

        if (
            obj.payment_method
            == Payment.PaymentMethod.SEPAY_RECONCILED
        ):

            return format_html(
                '<strong style="color:#b45309">'
                '{}'
                '</strong>',
                "✓ Admin đối soát SePay",
            )

        if (
            obj.payment_method
            == Payment.PaymentMethod.MANUAL
        ):

            return format_html(
                '<span style="color:#2563eb">'
                '{}'
                '</span>',
                "Admin duyệt thủ công",
            )

        if obj.status == Payment.Status.PAID:

            return "Chưa ghi nhận (dữ liệu cũ)"

        return "Chưa xác nhận"

    # ======================================
    # 1.6. HIỂN THỊ NGÀY TẠO
    # ======================================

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

    # ======================================
    # 1.7. HIỂN THỊ NGÀY DUYỆT
    # ======================================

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

    # ======================================
    # 1.8. NÚT XỬ LÝ THANH TOÁN
    # ======================================

    @admin.display(description="Xử lý thanh toán")
    def approve_link(self, obj):

        if not obj or not obj.pk:
            return "—"

        if obj.status == Payment.Status.PAID:

            if (
                obj.payment_method
                == Payment.PaymentMethod.SEPAY
            ):
                return "SePay đã xác nhận"

            if (
                obj.payment_method
                == Payment.PaymentMethod.SEPAY_RECONCILED
            ):
                return "Admin đã đối soát"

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

    # ======================================
    # 1.9. URL XỬ LÝ THANH TOÁN
    # ======================================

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

    # ======================================
    # 1.10. TRANG DUYỆT / TỪ CHỐI
    # ======================================

    def approve_payment_view(
        self,
        request,
        payment_id,
    ):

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

        if not self.has_change_permission(
            request,
            payment,
        ):

            raise PermissionDenied(
                "Bạn không có quyền xử lý giao dịch này."
            )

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

            # Admin duyệt thanh toán.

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

            # Admin từ chối thanh toán.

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

    # ======================================
    # 1.11. HÀM DUYỆT THANH TOÁN
    # ======================================

    def _approve_one(self, payment_id):

        return xac_nhan_thanh_toan(
            payment_id=payment_id,
            payment_method=Payment.PaymentMethod.MANUAL,
        )

    # ======================================
    # 1.12. HÀM TỪ CHỐI THANH TOÁN
    # ======================================

    def _reject_one(
        self,
        payment_id,
        rejection_reason,
    ):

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
                    .get(pk=payment_id)
                )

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

                if payment.sepay_transaction_id is not None:

                    return (
                        False,
                        "Giao dịch đã liên kết với SePay. "
                        "Vui lòng đối soát trước khi xử lý.",
                    )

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

                from apps.notifications.models import Notification

                student_id = payment.student_id

                course_name = payment.course.title

                reason_text = rejection_reason

                def notify_student():

                    try:

                        Notification.objects.create(
                            recipient_id=student_id,
                            title="Thanh toán bị từ chối",
                            message=(
                                f"Thanh toán khóa học {course_name} "
                                f"đã bị từ chối. "
                                f"Lý do: {reason_text}. "
                                "Vui lòng kiểm tra và gửi lại biên lai."
                            ),
                        )

                    except Exception:

                        logger.exception(
                            "Không thể gửi thông báo "
                            "từ chối thanh toán %s",
                            payment_id,
                        )

                transaction.on_commit(
                    notify_student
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

    # ======================================
    # 1.13. HIỂN THỊ ẢNH BIÊN LAI
    # ======================================

    @admin.display(description="Ảnh xác nhận")
    def payment_proof_preview(self, obj):

        if not obj.payment_proof:

            if (
                obj.payment_method
                == Payment.PaymentMethod.SEPAY
            ):
                return "SePay xác nhận"

            if (
                obj.payment_method
                == Payment.PaymentMethod.SEPAY_RECONCILED
            ):
                return "Admin đối soát SePay"

            return "Chưa có ảnh"

        return format_html(
            '<a href="{}" target="_blank" '
            'rel="noopener noreferrer">'
            '<img src="{}" '
            'style="width:100px;'
            'height:100px;'
            'object-fit:cover;'
            'border-radius:8px;" />'
            '</a>',
            obj.payment_proof.url,
            obj.payment_proof.url,
        )

    # ======================================
    # 1.14. ẢNH BIÊN LAI TRONG CHI TIẾT
    # ======================================

    @admin.display(
        description="Ảnh xác nhận chuyển khoản"
    )
    def payment_proof_image(self, obj):

        if not obj.payment_proof:

            if (
                obj.payment_method
                == Payment.PaymentMethod.SEPAY
            ):
                return (
                    "Giao dịch được SePay tự động xác nhận, "
                    "không yêu cầu ảnh biên lai."
                )

            if (
                obj.payment_method
                == Payment.PaymentMethod.SEPAY_RECONCILED
            ):
                return (
                    "Giao dịch đã được Admin đối soát "
                    "dựa trên dữ liệu ngân hàng SePay."
                )

            return "Chưa có ảnh xác nhận chuyển khoản"

        return format_html(
            '<a href="{}" target="_blank" '
            'rel="noopener noreferrer">'
            '<img src="{}" '
            'style="max-width:420px;'
            'max-height:420px;'
            'border-radius:10px;'
            'border:1px solid #ddd;" />'
            '</a>',
            obj.payment_proof.url,
            obj.payment_proof.url,
        )

    # ======================================
    # 1.15. HIỂN THỊ SỐ TIỀN
    # ======================================

    @admin.display(
        description="Số tiền",
        ordering="amount",
    )
    def so_tien_hien_thi(self, obj):

        if obj.amount is None:
            return "—"

        return f"{obj.amount:,.0f}".replace(",", ".")


# ==========================================
# 2. QUẢN LÝ GIAO DỊCH SEPAY
# ==========================================

@admin.register(SepayTransaction)
class SepayTransactionAdmin(admin.ModelAdmin):

    # ======================================
    # 2.1. DANH SÁCH GIAO DỊCH
    # ======================================

    list_display = (
        "transaction_id",
        "gateway",
        "account_number",
        "transfer_amount_display",
        "transfer_type_display",
        "payment_code",
        "status_badge",
        "linked_payment",
        "transaction_date",
        "processed_date",
        "reconcile_link",
    )

    list_filter = (
        "status",
        "transfer_type",
        "gateway",
        "transaction_at",
        "reconciled_at",
    )

    search_fields = (
        "=transaction_id",
        "account_number",
        "reference_code",
        "transfer_content",
        "payment_code",
        "reconciled_by__username",
        "reconciliation_reason",
    )

    list_select_related = (
        "payment",
        "reconciled_by",
    )

    ordering = (
        "-created_at",
    )

    list_per_page = 25

    actions = None

    # ======================================
    # 2.2. BẢO VỆ DỮ LIỆU GIAO DỊCH
    # ======================================

    readonly_fields = (
        "transaction_id",
        "gateway",
        "account_number",
        "transaction_at",
        "transfer_amount",
        "transfer_type",
        "transfer_content",
        "reference_code",
        "payment_code",
        "status",
        "processing_note",
        "created_at",
        "processed_at",
        "linked_payment",
        "reconciled_by",
        "reconciled_at",
        "reconciliation_reason",
        "reconcile_link",
    )

    fieldsets = (
        (
            "Thông tin giao dịch ngân hàng",
            {
                "fields": (
                    "transaction_id",
                    "gateway",
                    "account_number",
                    "transaction_at",
                    "transfer_amount",
                    "transfer_type",
                    "reference_code",
                ),
            },
        ),
        (
            "Thông tin chuyển khoản",
            {
                "fields": (
                    "transfer_content",
                    "payment_code",
                    "linked_payment",
                ),
            },
        ),
        (
            "Kết quả xử lý",
            {
                "fields": (
                    "status",
                    "processing_note",
                    "created_at",
                    "processed_at",
                ),
            },
        ),
        (
            "Thông tin Admin đối soát",
            {
                "fields": (
                    "reconciled_by",
                    "reconciled_at",
                    "reconciliation_reason",
                    "reconcile_link",
                ),
            },
        ),
    )

    # ======================================
    # 2.3. KIỂM TRA QUYỀN TRUY CẬP
    # ======================================

    def has_view_permission(self, request, obj=None):

        return (
            request.user.is_active
            and request.user.is_staff
            and (
                request.user.is_superuser
                or getattr(
                    request.user,
                    "role",
                    None,
                ) == "admin"
            )
            and super().has_view_permission(
                request,
                obj,
            )
        )

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False

    def has_reconciliation_permission(
        self,
        request,
        obj=None,
    ):

        return (
            self.has_view_permission(request, obj)
            and co_quyen_doi_soat(request.user)
        )

    # ======================================
    # 2.4. HIỂN THỊ SỐ TIỀN
    # ======================================

    @admin.display(
        description="Số tiền",
        ordering="transfer_amount",
    )
    def transfer_amount_display(self, obj):

        amount = obj.transfer_amount

        if amount is None:
            return "—"

        if amount == amount.to_integral_value():

            return (
                f"{amount:,.0f}".replace(",", ".")
                + " đ"
            )

        formatted_amount = (
            f"{amount:,.2f}"
            .replace(",", "_")
            .replace(".", ",")
            .replace("_", ".")
        )

        return f"{formatted_amount} đ"

    # ======================================
    # 2.5. HIỂN THỊ CHIỀU GIAO DỊCH
    # ======================================

    @admin.display(
        description="Chiều giao dịch",
        ordering="transfer_type",
    )
    def transfer_type_display(self, obj):

        if (
            obj.transfer_type
            == SepayTransaction.TransferType.IN
        ):

            return format_html(
                '<strong style="color:#15803d">'
                '{}'
                '</strong>',
                "↓ Tiền vào",
            )

        if (
            obj.transfer_type
            == SepayTransaction.TransferType.OUT
        ):

            return format_html(
                '<strong style="color:#dc2626">'
                '{}'
                '</strong>',
                "↑ Tiền ra",
            )

        return obj.get_transfer_type_display()

    # ======================================
    # 2.6. HIỂN THỊ TRẠNG THÁI XỬ LÝ
    # ======================================

    @admin.display(
        description="Trạng thái xử lý",
        ordering="status",
    )
    def status_badge(self, obj):

        if (
            obj.status
            == SepayTransaction.Status.PROCESSED
            and obj.reconciled_by_id is not None
        ):

            return format_html(
                '<strong style="color:#15803d">'
                '{}'
                '</strong>',
                "✓ Đã đối soát",
            )

        status_config = {
            SepayTransaction.Status.RECEIVED: (
                "#2563eb",
                "Đã tiếp nhận",
            ),
            SepayTransaction.Status.PROCESSED: (
                "#15803d",
                "✓ Thành công",
            ),
            SepayTransaction.Status.REVIEW: (
                "#b45309",
                "⚠ Cần đối soát",
            ),
            SepayTransaction.Status.FAILED: (
                "#dc2626",
                "✕ Xử lý thất bại",
            ),
        }

        color, label = status_config.get(
            obj.status,
            (
                "#6b7280",
                obj.get_status_display(),
            ),
        )

        return format_html(
            '<strong style="color:{}">'
            '{}'
            '</strong>',
            color,
            label,
        )

    # ======================================
    # 2.7. LIÊN KẾT THANH TOÁN
    # ======================================

    @admin.display(description="Thanh toán liên kết")
    def linked_payment(self, obj):

        if not obj or not obj.pk:
            return "—"

        try:

            payment = obj.payment

        except Payment.DoesNotExist:

            return "Chưa liên kết"

        url = reverse(
            "admin:payments_payment_change",
            args=[payment.pk],
        )

        return format_html(
            '<a href="{}">'
            'Thanh toán #{}'
            '</a>',
            url,
            payment.pk,
        )

    # ======================================
    # 2.8. THỜI GIAN GIAO DỊCH
    # ======================================

    @admin.display(
        description="Thời gian giao dịch",
        ordering="transaction_at",
    )
    def transaction_date(self, obj):

        if not obj.transaction_at:
            return "—"

        return timezone.localtime(
            obj.transaction_at
        ).strftime("%d/%m/%Y %H:%M:%S")

    # ======================================
    # 2.9. THỜI GIAN XỬ LÝ
    # ======================================

    @admin.display(
        description="Thời gian xử lý",
        ordering="processed_at",
    )
    def processed_date(self, obj):

        if not obj.processed_at:
            return "—"

        return timezone.localtime(
            obj.processed_at
        ).strftime("%d/%m/%Y %H:%M:%S")

    # ======================================
    # 2.10. NÚT ĐỐI SOÁT GIAO DỊCH
    # ======================================

    @admin.display(description="Đối soát giao dịch")
    def reconcile_link(self, obj):

        if not obj or not obj.pk:
            return "—"

        if obj.reconciled_by_id is not None:

            return format_html(
                '<strong style="color:#15803d">'
                '{}'
                '</strong>',
                "✓ Đã đối soát",
            )

        if (
            obj.status
            == SepayTransaction.Status.PROCESSED
        ):
            return "Đã xử lý"

        if (
            obj.status
            != SepayTransaction.Status.REVIEW
        ):
            return "—"

        if (
            obj.transfer_type
            != SepayTransaction.TransferType.IN
        ):
            return "Không phải tiền vào"

        payment_id = extract_payment_id(
            obj.transfer_content
        )

        if payment_id is None:
            return "Không có mã hợp lệ"

        url = reverse(
            "admin:payments_sepaytransaction_reconcile",
            args=[obj.pk],
        )

        return format_html(
            '<a class="button" '
            'style="background:#d97706;'
            'color:white;'
            'padding:8px 14px;'
            'border-radius:6px;'
            'display:inline-block;'
            'white-space:nowrap;" '
            'href="{}">'
            'Đối soát giao dịch'
            '</a>',
            url,
        )

    # ======================================
    # 2.11. URL ĐỐI SOÁT
    # ======================================

    def get_urls(self):

        custom_urls = [
            path(
                "<int:transaction_pk>/reconcile/",
                self.admin_site.admin_view(
                    self.reconcile_transaction_view
                ),
                name=(
                    "payments_sepaytransaction_reconcile"
                ),
            ),
        ]

        return custom_urls + super().get_urls()

    # ======================================
    # 2.12. TRANG ĐỐI SOÁT GIAO DỊCH
    # ======================================

    def reconcile_transaction_view(
        self,
        request,
        transaction_pk,
    ):

        if not self.has_reconciliation_permission(
            request
        ):

            raise PermissionDenied(
                "Bạn không có quyền đối soát "
                "giao dịch SePay."
            )

        sepay_transaction = get_object_or_404(
            SepayTransaction.objects.select_related(
                "reconciled_by",
            ),
            pk=transaction_pk,
        )

        if not self.has_reconciliation_permission(
            request,
            sepay_transaction,
        ):

            raise PermissionDenied(
                "Bạn không có quyền xử lý giao dịch này."
            )

        changelist_url = reverse(
            "admin:payments_sepaytransaction_changelist"
        )

        if (
            sepay_transaction.status
            != SepayTransaction.Status.REVIEW
        ):

            self.message_user(
                request,
                "Giao dịch không còn ở trạng thái "
                "cần đối soát.",
                messages.WARNING,
            )

            return redirect(changelist_url)

        if (
            sepay_transaction.transfer_type
            != SepayTransaction.TransferType.IN
        ):

            self.message_user(
                request,
                "Chỉ được đối soát giao dịch tiền vào.",
                messages.ERROR,
            )

            return redirect(changelist_url)

        # Tự tìm mã thanh toán từ nội dung
        # giao dịch ngân hàng.

        payment_id = extract_payment_id(
            sepay_transaction.transfer_content
        )

        payment = None

        if payment_id is not None:

            payment = (
                Payment.objects
                .select_related(
                    "student",
                    "course",
                    "enrollment",
                )
                .filter(pk=payment_id)
                .first()
            )

        # ==================================
        # 2.13. KIỂM TRA ĐIỀU KIỆN ĐỐI SOÁT
        # ==================================

        validation_errors = []

        from django.conf import settings

        expected_account = str(
            getattr(
                settings,
                "SEPAY_BANK_ACCOUNT",
                "",
            )
        ).strip()

        expected_gateway = str(
            getattr(
                settings,
                "SEPAY_BANK_GATEWAY",
                "",
            )
        ).strip()

        account_matches = bool(
            expected_account
            and sepay_transaction.account_number.strip()
            == expected_account
        )

        gateway_matches = bool(
            expected_gateway
            and sepay_transaction.gateway.casefold()
            == expected_gateway.casefold()
        )

        amount_matches = False

        time_difference_seconds = None

        transaction_before_payment = False

        transaction_used = Payment.objects.filter(
            sepay_transaction=sepay_transaction
        ).exists()

        if not account_matches:

            validation_errors.append(
                "Tài khoản nhận tiền không khớp "
                "cấu hình SePay."
            )

        if not gateway_matches:

            validation_errors.append(
                "Ngân hàng nhận tiền không khớp "
                "cấu hình SePay."
            )

        if transaction_used:

            validation_errors.append(
                "Giao dịch SePay đã được sử dụng."
            )

        if (
            sepay_transaction.reconciled_by_id is not None
            or sepay_transaction.reconciled_at is not None
            or sepay_transaction.reconciliation_reason
        ):

            validation_errors.append(
                "Giao dịch đã có thông tin đối soát."
            )

        if payment is None:

            validation_errors.append(
                "Không tìm thấy đơn thanh toán "
                "khớp với nội dung chuyển khoản."
            )

        else:

            payment_admin = self.admin_site._registry.get(
                Payment
            )

            if (
                payment_admin is None
                or not payment_admin.has_change_permission(
                    request,
                    payment,
                )
            ):

                raise PermissionDenied(
                    "Bạn không có quyền xử lý "
                    "đơn thanh toán này."
                )

            if payment.status != Payment.Status.PENDING:

                validation_errors.append(
                    "Đơn thanh toán không còn "
                    "ở trạng thái chờ duyệt."
                )

            if payment.sepay_transaction_id is not None:

                validation_errors.append(
                    "Đơn thanh toán đã liên kết "
                    "với giao dịch SePay khác."
                )

            amount_matches = (
                payment.amount > 0
                and payment.amount
                == sepay_transaction.transfer_amount
            )

            if not amount_matches:

                validation_errors.append(
                    "Số tiền chuyển khoản không khớp "
                    "số tiền học phí."
                )

            if (
                payment.enrollment.student_id
                != payment.student_id
                or payment.enrollment.course_id
                != payment.course_id
            ):

                validation_errors.append(
                    "Thông tin thanh toán không khớp "
                    "với đăng ký học."
                )

            time_difference_seconds = int(
                (
                    sepay_transaction.transaction_at
                    - payment.created_at
                ).total_seconds()
            )

            transaction_before_payment = (
                sepay_transaction.transaction_at
                < payment.created_at.replace(
                    microsecond=0
                )
            )

        can_reconcile = not validation_errors

        reconciliation_reason = ""

        verified_bank = False

        # ==================================
        # 2.14. XỬ LÝ YÊU CẦU POST
        # ==================================

        if request.method == "POST":

            reconciliation_reason = request.POST.get(
                "reconciliation_reason",
                "",
            ).strip()

            verified_bank = (
                request.POST.get("verified_bank")
                == "yes"
            )

            action = request.POST.get("action")

            if action != "reconcile":

                self.message_user(
                    request,
                    "Thao tác không hợp lệ.",
                    messages.ERROR,
                )

            elif not can_reconcile:

                self.message_user(
                    request,
                    "Giao dịch chưa đủ điều kiện đối soát.",
                    messages.ERROR,
                )

            elif not verified_bank:

                self.message_user(
                    request,
                    "Bạn phải xác nhận đã kiểm tra "
                    "và nhận đủ tiền trên tài khoản ngân hàng.",
                    messages.ERROR,
                )

            elif not reconciliation_reason:

                self.message_user(
                    request,
                    "Vui lòng nhập lý do đối soát.",
                    messages.ERROR,
                )

            elif len(reconciliation_reason) > 2000:

                self.message_user(
                    request,
                    "Lý do đối soát không được vượt quá "
                    "2000 ký tự.",
                    messages.ERROR,
                )

            else:

                # Hàm xử lý dùng chung sẽ khóa bản ghi
                # và kiểm tra lại toàn bộ điều kiện.

                confirmed, reason = (
                    doi_soat_giao_dich_sepay(
                        sepay_transaction_id=(
                            sepay_transaction.pk
                        ),
                        admin_user=request.user,
                        reconciliation_reason=(
                            reconciliation_reason
                        ),
                        verified_bank=verified_bank,
                    )
                )

                if confirmed:

                    self.message_user(
                        request,
                        (
                            f"Đã đối soát giao dịch SePay "
                            f"#{sepay_transaction.transaction_id}. "
                            f"Thanh toán #{payment_id} "
                            f"đã được xác nhận và phân lớp "
                            f"thành công."
                        ),
                        messages.SUCCESS,
                    )

                    return redirect(changelist_url)

                self.message_user(
                    request,
                    reason,
                    messages.ERROR,
                )

                return redirect(
                    "admin:payments_sepaytransaction_reconcile",
                    transaction_pk=sepay_transaction.pk,
                )

        # ==================================
        # 2.15. HIỂN THỊ GIAO DIỆN ĐỐI SOÁT
        # ==================================

        return render(
            request,
            "admin/payments/sepaytransaction/reconcile.html",
            {
                **self.admin_site.each_context(request),

                "title": "Đối soát giao dịch SePay",

                "opts": self.model._meta,

                "original": sepay_transaction,

                "sepay_transaction": sepay_transaction,

                "payment": payment,

                "payment_id": payment_id,

                "account_matches": account_matches,

                "gateway_matches": gateway_matches,

                "amount_matches": amount_matches,

                "transaction_used": transaction_used,

                "transaction_before_payment": (
                    transaction_before_payment
                ),

                "time_difference_seconds": (
                    time_difference_seconds
                ),

                "validation_errors": validation_errors,

                "can_reconcile": can_reconcile,

                "reconciliation_reason": (
                    reconciliation_reason
                ),

                "verified_bank": verified_bank,

                "changelist_url": changelist_url,
            },
        )
