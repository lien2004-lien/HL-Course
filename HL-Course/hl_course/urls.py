from django.contrib import admin
from django.urls import include, path

from .trang_chu import home_view

from django.conf import settings
from django.conf.urls.static import static

admin.site.site_header = "HL-Course | Quản trị hệ thống"
admin.site.site_title = "HL-Course Admin"
admin.site.index_title = "Bảng điều khiển quản trị"
admin.site.enable_nav_sidebar = False


urlpatterns = [
    path("admin/", admin.site.urls),

    path(
        "accounts/",
        include("apps.accounts.urls")
    ),

    path(
        "courses/",
        include("apps.courses.urls")
    ),

    path(
        "payments/",
        include("apps.payments.urls")
    ),

    path(
        "",
        home_view,
        name="home"
    ),

    path(
    "notifications/",
    include("apps.notifications.urls"),
),



]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )