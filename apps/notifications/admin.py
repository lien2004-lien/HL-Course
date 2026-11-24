from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    list_display = (
        "recipient",
        "sender",
        "class_group",
        "title_highlight",
        "is_read",
        "created_date",
    )

    list_filter = (
        "is_read",
        "class_group",
        "created_at",
    )

    search_fields = (
        "recipient__username",
        "sender__username",
        "title",
        "message",
    )

    readonly_fields = ("created_at",)
    @admin.display(description="Thông báo")
    def title_highlight(self, obj):
        if not obj.is_read:
            return format_html('<strong style="color:#b91c1c">🔴 {}</strong>', obj.title)
        return obj.title

    @admin.display(description="Ngày tạo", ordering="created_at")
    def created_date(self, obj):
        return timezone.localtime(obj.created_at).strftime("%d/%m/%Y %H:%M")
