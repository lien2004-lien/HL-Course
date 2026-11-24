
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import CourseClass


class BaiTap(models.Model):
    """
    Bài tập do giảng viên giao cho một lớp học.
    """

    lop_hoc = models.ForeignKey(
        CourseClass,
        on_delete=models.CASCADE,
        related_name="danh_sach_bai_tap",
        verbose_name="lớp học",
    )

    giang_vien = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="bai_tap_da_giao",
        limit_choices_to={"role": "teacher"},
        verbose_name="giảng viên",
    )

    tieu_de = models.CharField(
        max_length=255,
        verbose_name="tiêu đề bài tập",
    )

    mo_ta = models.TextField(
        verbose_name="mô tả bài tập",
    )

    tep_dinh_kem = models.FileField(
        upload_to="bai_tap/de_bai/",
        null=True,
        blank=True,
        verbose_name="tệp đề bài",
    )

    han_nop = models.DateTimeField(
        verbose_name="hạn nộp",
    )

    ngay_tao = models.DateTimeField(
        auto_now_add=True,
        verbose_name="ngày tạo",
    )

    ngay_cap_nhat = models.DateTimeField(
        auto_now=True,
        verbose_name="ngày cập nhật",
    )

    dang_hoat_dong = models.BooleanField(
        default=True,
        verbose_name="đang hoạt động",
    )

    class Meta:
        verbose_name = "bài tập"
        verbose_name_plural = "bài tập"
        ordering = ["-ngay_tao"]

    def clean(self):
        super().clean()

        if self.giang_vien_id:
            if self.giang_vien.role != User.Role.TEACHER:
                raise ValidationError(
                    "Người giao bài phải là giảng viên."
                )

        if self.lop_hoc_id and self.giang_vien_id:
            if self.lop_hoc.teacher_id != self.giang_vien_id:
                raise ValidationError(
                    "Giảng viên không phụ trách lớp học này."
                )

    def __str__(self):
        return f"{self.tieu_de} - {self.lop_hoc.name}"


class BaiNop(models.Model):
    """
    Lưu từng lần học viên nộp bài.
    Không giới hạn số lần nộp.
    """

    bai_tap = models.ForeignKey(
        BaiTap,
        on_delete=models.CASCADE,
        related_name="cac_lan_nop",
        verbose_name="bài tập",
    )

    hoc_vien = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="cac_bai_da_nop",
        limit_choices_to={"role": "student"},
        verbose_name="học viên",
    )

    tep_bai_lam = models.FileField(
        upload_to="bai_tap/bai_nop/",
        verbose_name="tệp bài làm",
    )

    ghi_chu = models.TextField(
        blank=True,
        default="",
        verbose_name="ghi chú của học viên",
    )

    thoi_gian_nop = models.DateTimeField(
        default=timezone.now,
        verbose_name="thời gian nộp",
    )

    diem = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="điểm",
    )

    nhan_xet = models.TextField(
        blank=True,
        default="",
        verbose_name="nhận xét của giảng viên",
    )

    nguoi_cham = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cac_bai_da_cham",
        verbose_name="người chấm",
    )

    thoi_gian_cham = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="thời gian chấm",
    )

    class Meta:
        verbose_name = "bài nộp"
        verbose_name_plural = "bài nộp"
        ordering = ["-thoi_gian_nop"]
        constraints = [
            models.UniqueConstraint(
                fields=["bai_tap", "hoc_vien"],
                name="unique_bai_nop_hoc_vien",
            )
        ]

        

    @property
    def nop_muon(self):
        return self.thoi_gian_nop > self.bai_tap.han_nop

    def clean(self):
        super().clean()

        if self.hoc_vien_id:
            if self.hoc_vien.role != User.Role.STUDENT:
                raise ValidationError(
                    "Tài khoản nộp bài phải là học viên."
                )

        if self.nguoi_cham_id:
            if self.nguoi_cham.role not in [
                User.Role.TEACHER,
                User.Role.ADMIN,
            ]:
                raise ValidationError(
                    "Người chấm phải là giảng viên hoặc quản trị viên."
                )

        if self.diem is not None:
            if self.diem < 0 or self.diem > 10:
                raise ValidationError(
                    "Điểm phải nằm trong khoảng từ 0 đến 10."
                )

    def __str__(self):
        return (
            f"{self.hoc_vien.username} - "
            f"{self.bai_tap.tieu_de}"
        )


class PhanHoiBaiTap(models.Model):

    bai_nop = models.ForeignKey(
        BaiNop,
        on_delete=models.CASCADE,
        related_name="cac_phan_hoi",
        verbose_name="bài nộp",
    )

    nguoi_gui = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="phan_hoi_bai_tap_da_gui",
        verbose_name="người gửi",
    )

    noi_dung = models.TextField(
        verbose_name="nội dung phản hồi",
    )

    thoi_gian_gui = models.DateTimeField(
        auto_now_add=True,
        verbose_name="thời gian gửi",
    )

    class Meta:
        verbose_name = "phản hồi bài tập"
        verbose_name_plural = "phản hồi bài tập"
        ordering = ["thoi_gian_gui", "id"]

    def __str__(self):
        return (
            f"{self.nguoi_gui.username} - "
            f"{self.bai_nop.bai_tap.tieu_de}"
        )
