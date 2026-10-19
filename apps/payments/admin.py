from django.contrib import admin
from django.utils.html import format_html

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "course",
        "amount",
        "status",
        "payment_proof_preview",
        "created_at",
        "paid_at",
    )

    list_filter = (
        "status",
        "course",
    )

    search_fields = (
        "student__username",
        "student__email",
        "course__title",
    )

    readonly_fields = (
        "payment_proof_image",
    )

    @admin.display(description="Ảnh xác nhận")
    def payment_proof_preview(self, obj):
        if not obj.payment_proof:
            return "Chưa có ảnh"

        return format_html(
            '<img src="{}" style="width:100px;height:100px;object-fit:cover;border-radius:8px;" />',
            obj.payment_proof.url,
        )

    @admin.display(description="Ảnh xác nhận chuyển khoản")
    def payment_proof_image(self, obj):
        if not obj.payment_proof:
            return "Chưa có ảnh xác nhận chuyển khoản"

        return format_html(
            '<img src="{}" style="max-width:420px;max-height:420px;border-radius:10px;border:1px solid #ddd;" />',
            obj.payment_proof.url,
        )