
import logging

from django.contrib import admin, messages
from django.db import transaction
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
        "status",
        "payment_proof_preview",
        "created_at",
        "paid_at",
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
    )

    actions = (
        "confirm_verified_payments",
    )

    # ==========================================
    # XÁC NHẬN THANH TOÁN VÀ PHÂN LỚP
    # ==========================================

    @admin.action(
        description="Xác nhận giao dịch đã đối soát với ngân hàng"
    )
    def confirm_verified_payments(self, request, queryset):

        # Chỉ superuser được xác nhận giao dịch.
        if not request.user.is_superuser:
            self.message_user(
                request,
                "Chỉ superuser được phép xác nhận thanh toán.",
                level=messages.ERROR,
            )
            return

        confirmed = 0
        skipped = 0
        failed = 0

        # Lấy ID trước khi xử lý để mỗi giao dịch
        # có transaction riêng.
        payment_ids = list(
            queryset.order_by("id").values_list(
                "id",
                flat=True,
            )
        )

        for payment_id in payment_ids:

            try:
                # Thanh toán và phân lớp phải
                # thành công cùng nhau.
                with transaction.atomic():

                    payment = (
                        Payment.objects
                        .select_for_update()
                        .select_related(
                            "enrollment",
                            "course",
                        )
                        .get(pk=payment_id)
                    )

                    # Bỏ qua giao dịch đã xử lý
                    # hoặc chưa có ảnh biên lai.
                    if (
                        payment.status
                        != Payment.Status.PENDING
                        or not payment.payment_proof
                    ):
                        skipped += 1
                        continue

                    # ==================================
                    # BƯỚC 1: XÁC NHẬN THANH TOÁN
                    # ==================================

                    # Admin phải kiểm tra giao dịch
                    # thực tế trên tài khoản ngân hàng
                    # trước khi chạy action này.
                    payment.status = Payment.Status.PAID
                    payment.paid_at = timezone.now()

                    payment.save(
                        update_fields=[
                            "status",
                            "paid_at",
                        ]
                    )

                    # ==================================
                    # BƯỚC 2: PHÂN LỚP TỰ ĐỘNG
                    # ==================================

                    class_group = (
                        assign_enrollment_to_class(
                            payment.enrollment
                        )
                    )

                    # Nếu không phân được lớp,
                    # rollback cả trạng thái PAID.
                    if class_group is None:
                        raise ValueError(
                            "Không thể phân lớp cho "
                            f"giao dịch #{payment.id}."
                        )

                # Chỉ đếm thành công sau khi
                # transaction đã commit.
                confirmed += 1

            except Exception:

                failed += 1

                # Ghi lỗi để kiểm tra trong log.
                logger.exception(
                    "Lỗi xác nhận thanh toán "
                    "và phân lớp cho Payment ID=%s",
                    payment_id,
                )

        # ==========================================
        # HIỂN THỊ KẾT QUẢ CHO ADMIN
        # ==========================================

        if confirmed > 0:
            self.message_user(
                request,
                (
                    f"Đã xác nhận thanh toán và "
                    f"phân lớp thành công "
                    f"{confirmed} giao dịch."
                ),
                level=messages.SUCCESS,
            )

        if skipped > 0:
            self.message_user(
                request,
                (
                    f"Đã bỏ qua {skipped} giao dịch "
                    f"do đã xử lý hoặc chưa có biên lai."
                ),
                level=messages.WARNING,
            )

        if failed > 0:
            self.message_user(
                request,
                (
                    f"Có {failed} giao dịch xử lý "
                    f"thất bại. Vui lòng kiểm tra "
                    f"nhật ký hệ thống."
                ),
                level=messages.ERROR,
            )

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
