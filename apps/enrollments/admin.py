from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone

from .models import Enrollment


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "course",
        "payment_status_display",
        "class_group",
        "enrolled_date",
    )

    list_filter = (
        "student",
        "course",
        "class_group",
        "enrolled_at",
    )

    search_fields = (
        "student__username",
        "student__email",
        "course__title",
        "class_group__name",
    )

    @admin.display(
        description="Thanh toán"
    )
    def payment_status_display(self, obj):

        try:
            payment = obj.payment
            if payment.status == "pending" and payment.payment_proof:
                return format_html('<strong style="color:#b91c1c">🔴 CHỜ DUYỆT</strong>')
            return payment.get_status_display()

        except Exception:
            return "Chưa có thanh toán"
    @admin.display(description="Ngày đăng ký", ordering="enrolled_at")
    def enrolled_date(self, obj):
        return timezone.localtime(obj.enrolled_at).strftime("%d/%m/%Y %H:%M")
