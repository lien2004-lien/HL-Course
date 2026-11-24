
from django.conf import settings
from django.db import models



import uuid


class Notification(models.Model):

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_notifications",
        verbose_name="người nhận",
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
        verbose_name="người gửi",
    )

    class_group = models.ForeignKey(
        "courses.CourseClass",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
        verbose_name="lớp học",
    )

    batch_id = models.UUIDField(
    null=True,
    blank=True,
    db_index=True,
    editable=False,
    verbose_name="Mã đợt gửi",
)

    title = models.CharField(max_length=200, verbose_name="tiêu đề")

    message = models.TextField(verbose_name="nội dung")

    is_read = models.BooleanField(default=False, verbose_name="đã đọc")

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="ngày tạo",
    )

    class Meta:
        verbose_name = "thông báo"
        verbose_name_plural = "thông báo"
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.recipient.username} - "
            f"{self.title}"
        )
