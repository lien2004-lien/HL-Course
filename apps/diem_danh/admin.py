from django.contrib import admin
from .models import DiemDanh


@admin.register(DiemDanh)
class DiemDanhAdmin(admin.ModelAdmin):

    list_display = (
        "hoc_vien",
        "lop_hoc",
        "buoi_hoc",
        "trang_thai",
        "nguoi_diem_danh",
        "thoi_gian_diem_danh",
    )

    list_filter = (
        "trang_thai",
        "lop_hoc",
        "thoi_gian_diem_danh",
    )

    search_fields = (
        "hoc_vien__username",
        "hoc_vien__email",
        "lop_hoc__name",
    )

    list_per_page = 20