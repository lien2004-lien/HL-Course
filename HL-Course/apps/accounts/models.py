from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        STUDENT = "student", "Học viên"
        TEACHER = "teacher", "Giảng viên"
        ADMIN = "admin", "Quản trị viên"

    # Gmail duy nhất cho mỗi tài khoản
    email = models.EmailField(
        unique=True,
        verbose_name="Gmail",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        verbose_name="vai trò",
    )

    class Meta:
        verbose_name = "người dùng"
        verbose_name_plural = "người dùng"

    def __str__(self):
        return self.email or self.username