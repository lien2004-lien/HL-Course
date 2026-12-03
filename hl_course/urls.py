
from django.contrib import admin
from django.urls import include, path, re_path
from django.conf import settings
from django.views.static import serve

from .trang_chu import home_view


# ==========================================
# CẤU HÌNH TRANG QUẢN TRỊ
# ==========================================

admin.site.site_header = "HL-Course | Quản trị hệ thống"
admin.site.site_title = "HL-Course Admin"
admin.site.index_title = "Bảng điều khiển quản trị"
admin.site.enable_nav_sidebar = True


# ==========================================
# ĐƯỜNG DẪN CHÍNH CỦA HL-COURSE
# ==========================================

urlpatterns = [

    # Trang quản trị
    path(
        "admin/",
        admin.site.urls,
    ),

    # Tài khoản: đăng nhập, đăng ký, giảng viên
    path(
        "accounts/",
        include("apps.accounts.urls"),
    ),

    # Khóa học
    path(
        "courses/",
        include("apps.courses.urls"),
    ),

    # Thanh toán
    path(
        "payments/",
        include("apps.payments.urls"),
    ),

    # Điểm danh
    path(
        "diem-danh/",
        include("apps.diem_danh.urls"),
    ),

    # Thông báo
    path(
        "notifications/",
        include("apps.notifications.urls"),
    ),

    # Bài tập
    path(
        "bai-tap/",
        include("apps.bai_tap.urls"),
    ),

    # Trang chủ
    path(
        "",
        home_view,
        name="home",
    ),

]


# ==========================================
# HIỂN THỊ HÌNH ẢNH VÀ MEDIA
# CHỈ DÙNG KIỂM THỬ LOCAL VÀ NGROK
# ==========================================

urlpatterns += [
    re_path(
        r"^media/(?P<path>.*)$",
        serve,
        {
            "document_root": settings.MEDIA_ROOT,
        },
    ),
]
