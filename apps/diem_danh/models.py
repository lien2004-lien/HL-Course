from django.db import models
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.courses.models import CourseClass, Schedule


class DiemDanh(models.Model):

    class TrangThai(models.TextChoices):
        CO_MAT = "present", "Có mặt"
        VANG_MAT = "absent", "Vắng mặt"
        DI_MUON = "late", "Đi muộn"
        CO_PHEP = "excused", "Vắng có phép"

    buoi_hoc = models.ForeignKey(
        Schedule,
        on_delete=models.CASCADE,
        related_name="danh_sach_diem_danh",
        verbose_name="buổi học",
    )

    lop_hoc = models.ForeignKey(
        CourseClass,
        on_delete=models.CASCADE,
        related_name="danh_sach_diem_danh",
        verbose_name="lớp học",
    )

    hoc_vien = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="cac_lan_diem_danh",
        limit_choices_to={"role": "student"},
        verbose_name="học viên",
    )

    trang_thai = models.CharField(
        max_length=20,
        choices=TrangThai.choices,
        default=TrangThai.CO_MAT,
        verbose_name="trạng thái",
    )

    ghi_chu = models.TextField(
        blank=True,
        default="",
        verbose_name="ghi chú",
    )

    nguoi_diem_danh = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cac_buoi_da_diem_danh",
        verbose_name="người điểm danh",
    )

    thoi_gian_diem_danh = models.DateTimeField(
        auto_now=True,
        verbose_name="thời gian cập nhật",
    )

    class Meta:
        verbose_name = "điểm danh"
        verbose_name_plural = "điểm danh"
        constraints = [
            models.UniqueConstraint(
                fields=["buoi_hoc", "hoc_vien"],
                name="unique_diem_danh_buoi_hoc_hoc_vien",
            )
        ]
        ordering = ["-thoi_gian_diem_danh"]

    def clean(self):
        super().clean()

        if self.buoi_hoc_id and self.lop_hoc_id:
            if self.buoi_hoc.class_group_id != self.lop_hoc_id:
                raise ValidationError(
                    "Buổi học không thuộc lớp học đã chọn."
                )

        if self.hoc_vien_id:
            if self.hoc_vien.role != User.Role.STUDENT:
                raise ValidationError(
                    "Tài khoản được chọn không phải học viên."
                )

        if self.nguoi_diem_danh_id:
            if self.nguoi_diem_danh.role not in [
                User.Role.TEACHER,
                User.Role.ADMIN,
            ]:
                raise ValidationError(
                    "Người điểm danh phải là giảng viên hoặc quản trị viên."
                )

    def __str__(self):
        return (
            f"{self.hoc_vien.username} - "
            f"{self.buoi_hoc} - "
            f"{self.get_trang_thai_display()}"
        )