from django.db import models

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment


class Payment(models.Model):

    class Status(models.TextChoices):
        PENDING = "pending", "Chờ thanh toán"
        PAID = "paid", "Đã thanh toán"
        CANCELLED = "cancelled", "Đã hủy"
        REJECTED = "rejected", "Bị từ chối"

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="payments",
        limit_choices_to={"role": "student"},
        verbose_name="học viên",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name="khóa học",
    )

    enrollment = models.OneToOneField(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="payment",
        verbose_name="đăng ký học",
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        verbose_name="số tiền",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="trạng thái",
    )

    payment_proof = models.ImageField(
        upload_to="payments/proofs/",
        null=True,
        blank=True,
        verbose_name="ảnh xác nhận chuyển khoản",
    )

    rejection_reason = models.TextField(blank=True, default="", verbose_name="lý do từ chối")
    rejected_at = models.DateTimeField(null=True, blank=True, verbose_name="ngày từ chối")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="ngày tạo")

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="ngày thanh toán",
    )

    class Meta:
        verbose_name = "thanh toán"
        verbose_name_plural = "thanh toán"

    def __str__(self):
        return f"{self.student.username} - {self.course.title} - {self.status}"