
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        STUDENT = "student", "Học viên"
        TEACHER = "teacher", "Giảng viên"
        ADMIN = "admin", "Quản trị viên"

    email = models.EmailField(
        unique=True,
        verbose_name="Email",
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        verbose_name="Vai trò",
    )

    avatar = models.ImageField(
        upload_to="avatars/",
        blank=True,
        null=True,
        verbose_name="Ảnh đại diện",
    )

    class Meta:
        verbose_name = "người dùng"
        verbose_name_plural = "người dùng"

    # Họ và tên theo thứ tự tiếng Việt
    def get_full_name(self):
        return " ".join(
            part.strip()
            for part in (self.last_name, self.first_name)
            if part and part.strip()
        )

    # Tên gọi ngắn
    def get_short_name(self):
        return self.first_name or self.username

    def __str__(self):
        return self.email or self.username
