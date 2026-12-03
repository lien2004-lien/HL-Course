
from django.db import models

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment


# ==========================================
# 1. MODEL GIAO DỊCH SEPAY
# ==========================================

class SepayTransaction(models.Model):

    # ==========================================
    # TRẠNG THÁI XỬ LÝ GIAO DỊCH
    # ==========================================

    class Status(models.TextChoices):
        RECEIVED = "received", "Đã tiếp nhận"
        PROCESSED = "processed", "Đã xử lý thành công"
        REVIEW = "review", "Cần đối soát"
        FAILED = "failed", "Xử lý thất bại"

    # ==========================================
    # CHIỀU GIAO DỊCH
    # ==========================================

    class TransferType(models.TextChoices):
        IN = "in", "Tiền vào"
        OUT = "out", "Tiền ra"

    # ==========================================
    # ID GIAO DỊCH SEPAY
    # ==========================================

    transaction_id = models.PositiveBigIntegerField(
        unique=True,
        verbose_name="ID giao dịch SePay",
    )

    # ==========================================
    # THÔNG TIN NGÂN HÀNG
    # ==========================================

    gateway = models.CharField(
        max_length=100,
        verbose_name="ngân hàng",
    )

    account_number = models.CharField(
        max_length=100,
        verbose_name="số tài khoản ngân hàng",
    )

    # ==========================================
    # THỜI GIAN GIAO DỊCH
    # ==========================================

    transaction_at = models.DateTimeField(
        verbose_name="thời gian giao dịch",
    )

    # ==========================================
    # SỐ TIỀN GIAO DỊCH
    # ==========================================

    transfer_amount = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        verbose_name="số tiền giao dịch",
    )

    # ==========================================
    # CHIỀU GIAO DỊCH
    # ==========================================

    transfer_type = models.CharField(
        max_length=10,
        choices=TransferType.choices,
        verbose_name="chiều giao dịch",
    )

    # ==========================================
    # NỘI DUNG CHUYỂN KHOẢN
    # ==========================================

    transfer_content = models.TextField(
        blank=True,
        default="",
        verbose_name="nội dung chuyển khoản",
    )

    # ==========================================
    # MÃ THAM CHIẾU NGÂN HÀNG
    # ==========================================

    reference_code = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="mã tham chiếu ngân hàng",
    )

    # ==========================================
    # MÃ THANH TOÁN
    # ==========================================

    payment_code = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name="mã thanh toán",
    )

    # ==========================================
    # TRẠNG THÁI XỬ LÝ
    # ==========================================

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RECEIVED,
        db_index=True,
        verbose_name="trạng thái xử lý",
    )

    # ==========================================
    # GHI CHÚ XỬ LÝ
    # ==========================================

    processing_note = models.TextField(
        blank=True,
        default="",
        verbose_name="ghi chú xử lý",
    )

    # ==========================================
    # THỜI GIAN TIẾP NHẬN
    # ==========================================

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="thời gian tiếp nhận",
    )

    # ==========================================
    # THỜI GIAN XỬ LÝ THÀNH CÔNG
    # ==========================================

    processed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="thời gian xử lý",
    )

    # ==========================================
    # ADMIN THỰC HIỆN ĐỐI SOÁT
    # ==========================================

    reconciled_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="reconciled_sepay_transactions",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Admin thực hiện đối soát",
    )

    # ==========================================
    # THỜI GIAN ADMIN ĐỐI SOÁT
    # ==========================================

    reconciled_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        verbose_name="thời gian đối soát",
    )

    # ==========================================
    # LÝ DO ADMIN ĐỐI SOÁT
    # ==========================================

    reconciliation_reason = models.TextField(
        blank=True,
        default="",
        editable=False,
        verbose_name="lý do đối soát",
        help_text=(
            "Lưu lý do Admin xác nhận giao dịch "
            "không được SePay tự động xử lý."
        ),
    )

    # ==========================================
    # CẤU HÌNH DJANGO ADMIN
    # ==========================================

    class Meta:
        verbose_name = "giao dịch SePay"
        verbose_name_plural = "giao dịch SePay"
        ordering = ["-created_at"]

    # ==========================================
    # HIỂN THỊ THÔNG TIN GIAO DỊCH
    # ==========================================

    def __str__(self):
        return (
            f"SePay #{self.transaction_id} - "
            f"{self.transfer_amount} VNĐ - "
            f"{self.get_status_display()}"
        )


# ==========================================
# 2. MODEL THANH TOÁN KHÓA HỌC
# ==========================================

class Payment(models.Model):

    # ==========================================
    # TRẠNG THÁI THANH TOÁN
    # ==========================================

    class Status(models.TextChoices):
        PENDING = "pending", "Chờ duyệt thanh toán"
        PAID = "paid", "Đã thanh toán"
        REJECTED = "rejected", "Thanh toán bị từ chối"
        CANCELLED = "cancelled", "Đã hủy"

    # ==========================================
    # PHƯƠNG THỨC XÁC NHẬN THANH TOÁN
    # ==========================================

    class PaymentMethod(models.TextChoices):
        MANUAL = "manual", "Admin duyệt thủ công"

        SEPAY = "sepay", "SePay tự động xác nhận"

        SEPAY_RECONCILED = (
            "sepay_reconciled",
            "Admin đối soát SePay",
        )

    # ==========================================
    # THÔNG TIN HỌC VIÊN
    # ==========================================

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="payments",
        limit_choices_to={"role": "student"},
        verbose_name="học viên",
    )

    # ==========================================
    # THÔNG TIN KHÓA HỌC
    # ==========================================

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name="khóa học",
    )

    # ==========================================
    # THÔNG TIN ĐĂNG KÝ HỌC
    # ==========================================

    enrollment = models.OneToOneField(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="payment",
        verbose_name="đăng ký học",
    )

    # ==========================================
    # SỐ TIỀN CẦN THANH TOÁN
    # ==========================================

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        verbose_name="số tiền",
    )

    # ==========================================
    # TRẠNG THÁI THANH TOÁN
    # ==========================================

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="trạng thái",
    )

    # ==========================================
    # PHƯƠNG THỨC XÁC NHẬN THANH TOÁN
    # ==========================================

    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        null=True,
        blank=True,
        verbose_name="phương thức xác nhận",
    )

    # ==========================================
    # LIÊN KẾT GIAO DỊCH SEPAY
    # ==========================================

    sepay_transaction = models.OneToOneField(
        SepayTransaction,
        on_delete=models.PROTECT,
        related_name="payment",
        null=True,
        blank=True,
        verbose_name="giao dịch SePay",
    )

    # ==========================================
    # ẢNH BIÊN LAI CHUYỂN KHOẢN
    # ==========================================

    payment_proof = models.ImageField(
        upload_to="payments/proofs/",
        null=True,
        blank=True,
        verbose_name="ảnh xác nhận chuyển khoản",
    )

    # ==========================================
    # LÝ DO ADMIN TỪ CHỐI THANH TOÁN
    # ==========================================

    rejection_reason = models.TextField(
        blank=True,
        default="",
        verbose_name="lý do từ chối thanh toán",
        help_text=(
            "Nhập lý do khi từ chối thanh toán. "
            "Ví dụ: Số tiền chuyển khoản chưa đủ học phí."
        ),
    )

    # ==========================================
    # THỜI GIAN ADMIN TỪ CHỐI
    # ==========================================

    rejected_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="ngày từ chối thanh toán",
    )

    # ==========================================
    # NGÀY TẠO THANH TOÁN
    # ==========================================

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="ngày tạo",
    )

    # ==========================================
    # NGÀY XÁC NHẬN THANH TOÁN
    # ==========================================

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="ngày thanh toán",
    )

    # ==========================================
    # CẤU HÌNH HIỂN THỊ DJANGO ADMIN
    # ==========================================

    class Meta:
        verbose_name = "thanh toán"
        verbose_name_plural = "thanh toán"

    # ==========================================
    # HIỂN THỊ THÔNG TIN THANH TOÁN
    # ==========================================

    def __str__(self):
        return (
            f"{self.student.username} - "
            f"{self.course.title} - "
            f"{self.get_status_display()}"
        )
