from django.db import models

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment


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
    # NGÀY ADMIN DUYỆT THANH TOÁN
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