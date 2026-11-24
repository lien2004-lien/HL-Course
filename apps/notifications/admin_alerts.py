"""Thông báo nội bộ cho quản trị viên; không gửi email/đối soát ngân hàng."""
from django.contrib.auth import get_user_model
from django.db.models import Q
from .models import Notification


def notify_admins(*, title, message, sender=None, sender_id=None):
    User = get_user_model()
    recipients = User.objects.filter(is_active=True).filter(
        Q(is_superuser=True)
        | Q(is_staff=True, role="admin")
    ).distinct()
    Notification.objects.bulk_create([
        Notification(recipient=user, sender_id=sender_id if sender_id is not None else (sender.pk if sender else None), title=title, message=message)
        for user in recipients
    ])
