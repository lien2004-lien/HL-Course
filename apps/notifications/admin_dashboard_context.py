from django.db.models import Q
from apps.payments.models import Payment
from .models import Notification


def admin_payment_alerts(request):
    user = request.user
    if not user.is_authenticated or not user.is_staff or not (user.is_superuser or getattr(user, "role", "") == "admin"):
        return {"admin_pending_payment_count": 0, "admin_new_registration_count": 0}
    return {
        "admin_pending_payment_count": Payment.objects.filter(status=Payment.Status.PENDING, payment_proof__isnull=False).exclude(payment_proof="").count(),
        "admin_new_registration_count": Notification.objects.filter(recipient=user, is_read=False, title="Đăng ký khóa học mới").count(),
    }
