from django.db import models

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass


class Enrollment(models.Model):

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="enrollments",
        limit_choices_to={"role": "student"},
        verbose_name="học viên",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="khóa học",
    )

    class_group = models.ForeignKey(
        CourseClass,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enrollments",
        verbose_name="lớp học",
    )

    enrolled_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="ngày đăng ký",
    )

    class Meta:
        verbose_name = "đăng ký học"
        verbose_name_plural = "đăng ký học"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "course"],
                name="unique_student_course",
            )
        ]

    def __str__(self):
        return (
            f"{self.student.username} - "
            f"{self.course.title}"
        )

    @property
    def payment_status(self):
        try:
            return self.payment.status
        except Exception:
            return "Chưa thanh toán"

    @property
    def class_name(self):
        if self.class_group:
            return self.class_group.name

        return "Chưa phân lớp"