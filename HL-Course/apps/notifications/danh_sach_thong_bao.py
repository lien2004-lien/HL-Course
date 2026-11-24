
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from .models import Notification


@login_required
def student_notifications(request):

    if request.user.role not in {"student", "teacher"} and not request.user.is_superuser:
        raise PermissionDenied(
            "Bạn không có quyền xem thông báo."
        )

    notifications = (
        Notification.objects
        .filter(recipient=request.user)
        .select_related(
            "sender",
            "class_group",
        )
        .order_by("-created_at")
    )

    unread_count = notifications.filter(
        is_read=False
    ).count()

    return render(
        request,
        "notifications/student_notifications.html",
        {
            "notifications": notifications,
            "unread_count": unread_count,
            "is_teacher": request.user.role == "teacher",
        },
    )
