from django.contrib import admin

from .models import BaiTap, BaiNop


class BaiNopInline(admin.TabularInline):
    model = BaiNop
    extra = 0
    readonly_fields = (
        "thoi_gian_nop",
        "diem",
        "nhan_xet",
        "nguoi_cham",
        "thoi_gian_cham",
    )


@admin.register(BaiTap)
class BaiTapAdmin(admin.ModelAdmin):
    list_display = (
        "tieu_de",
        "lop_hoc",
        "giang_vien",
        "han_nop",
        "dang_hoat_dong",
    )

    list_filter = (
        "dang_hoat_dong",
        "han_nop",
    )

    search_fields = (
        "tieu_de",
        "lop_hoc__name",
        "giang_vien__username",
    )

    inlines = [BaiNopInline]


@admin.register(BaiNop)
class BaiNopAdmin(admin.ModelAdmin):
    list_display = (
        "bai_tap",
        "hoc_vien",
        "thoi_gian_nop",
        "nop_muon",
        "diem",
    )

    list_filter = (
        "thoi_gian_nop",
        "diem",
    )

    search_fields = (
        "bai_tap__tieu_de",
        "hoc_vien__username",
    )

    readonly_fields = (
        "thoi_gian_nop",
        "nguoi_cham",
        "thoi_gian_cham",
    )