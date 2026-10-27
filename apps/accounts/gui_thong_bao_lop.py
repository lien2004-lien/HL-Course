
import uuid

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)

from apps.courses.models import CourseClass
from apps.enrollments.models import Enrollment
from apps.notifications.models import Notification
from apps.payments.models import Payment


# ==========================================
# FORM GỬI THÔNG BÁO CHO HỌC VIÊN
# ==========================================
class ClassNotificationForm(forms.Form):

    title = forms.CharField(
        label="Tiêu đề thông báo",
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "class": "hl-input",
                "placeholder": (
                    "Ví dụ: Thay đổi lịch học tuần này"
                ),
            }
        ),
    )

    message = forms.CharField(
        label="Nội dung thông báo",
        max_length=5000,
        widget=forms.Textarea(
            attrs={
                "class": "hl-input",
                "rows": 7,
                "placeholder": (
                    "Nhập nội dung gửi đến học viên..."
                ),
            }
        ),
    )


# ==========================================
# GIẢNG VIÊN GỬI THÔNG BÁO CHO LỚP
# ==========================================
@login_required
def send_class_notification(request, class_id):

    # --------------------------------------
    # 1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # --------------------------------------
    if getattr(request.user, "role", "") != "teacher":
        raise PermissionDenied(
            "Chỉ giảng viên được gửi thông báo."
        )

    # --------------------------------------
    # 2. KIỂM TRA LỚP THUỘC GIẢNG VIÊN
    # --------------------------------------
    class_group = get_object_or_404(
        CourseClass.objects.select_related("course"),
        pk=class_id,
        teacher=request.user,
        is_active=True,
    )

    # --------------------------------------
    # 3. LẤY HỌC VIÊN ĐỦ ĐIỀU KIỆN
    # --------------------------------------
    # Khóa học có phí: đã thanh toán
    # Khóa học miễn phí: giá bằng 0
    students = (
        Enrollment.objects
        .filter(class_group=class_group)
        .filter(
            Q(payment__status=Payment.Status.PAID)
            | Q(course__price=0)
        )
        .values_list("student_id", flat=True)
        .distinct()
    )

    student_ids = list(students)

    # --------------------------------------
    # 4. XỬ LÝ FORM GỬI THÔNG BÁO
    # --------------------------------------
    if request.method == "POST":

        form = ClassNotificationForm(request.POST)

        if form.is_valid():

            if not student_ids:
                form.add_error(
                    None,
                    (
                        "Lớp chưa có học viên đủ "
                        "điều kiện nhận thông báo."
                    ),
                )

            else:
                title = form.cleaned_data["title"]
                content = form.cleaned_data["message"]

                # Mỗi lần gửi có một mã riêng.
                # Tất cả học viên trong cùng lần
                # gửi sử dụng chung batch_id.
                batch_id = uuid.uuid4()

                # --------------------------------
                # 5. LƯU THÔNG BÁO VÀO DATABASE
                # --------------------------------
                with transaction.atomic():

                    notifications = [
                        Notification(
                            recipient_id=student_id,
                            sender=request.user,
                            class_group=class_group,
                            title=title,
                            message=content,
                            batch_id=batch_id,
                        )
                        for student_id in student_ids
                    ]

                    Notification.objects.bulk_create(
                        notifications
                    )

                # --------------------------------
                # 6. THÔNG BÁO THÀNH CÔNG
                # --------------------------------
                messages.success(
                    request,
                    (
                        f"Đã gửi thông báo thành công "
                        f"cho {len(student_ids)} học viên."
                    ),
                )

                return redirect(
                    "accounts:teacher_dashboard"
                )

    else:
        form = ClassNotificationForm()

    # --------------------------------------
    # 7. HIỂN THỊ TRANG GỬI THÔNG BÁO
    # --------------------------------------
    return render(
        request,
        "accounts/gui_thong_bao_lop.html",
        {
            "form": form,
            "class_group": class_group,
            "student_count": len(student_ids),
        },
    )
