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


# ==========================================================
# 1. FORM GỬI THÔNG BÁO CHO HỌC VIÊN
# ==========================================================

class ClassNotificationForm(forms.Form):

    title = forms.CharField(
        label="Tiêu đề thông báo",
        max_length=200,
        required=True,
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
        required=True,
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

    # ======================================================
    # CHUẨN HÓA TIÊU ĐỀ
    # ======================================================

    def clean_title(self):

        title = self.cleaned_data["title"].strip()

        if not title:
            raise forms.ValidationError(
                "Vui lòng nhập tiêu đề thông báo."
            )

        return title

    # ======================================================
    # CHUẨN HÓA NỘI DUNG
    # ======================================================

    def clean_message(self):

        message = self.cleaned_data["message"].strip()

        if not message:
            raise forms.ValidationError(
                "Vui lòng nhập nội dung thông báo."
            )

        return message


# ==========================================================
# 2. GIẢNG VIÊN GỬI THÔNG BÁO CHO LỚP
# ==========================================================

@login_required
def send_class_notification(request, class_id):

    # ======================================================
    # 2.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != "teacher":

        raise PermissionDenied(
            "Chỉ giảng viên mới được gửi thông báo."
        )

    teacher = request.user

    # ======================================================
    # 2.2. KIỂM TRA LỚP THUỘC GIẢNG VIÊN
    # ======================================================

    class_group = get_object_or_404(
        CourseClass.objects.select_related(
            "course",
            "teacher",
        ),
        pk=class_id,
        teacher=teacher,
        is_active=True,
    )

    # ======================================================
    # 2.3. LẤY DANH SÁCH HỌC VIÊN ĐỦ ĐIỀU KIỆN
    # ======================================================

    # Khóa học có phí:
    #   Học viên phải thanh toán thành công.
    #
    # Khóa học miễn phí:
    #   Học viên đã đăng ký và được phân lớp.
    #
    # Chỉ lấy học viên thuộc lớp đang được chọn.

    student_ids = list(
        Enrollment.objects
        .filter(
            class_group=class_group
        )
        .filter(
            Q(
                payment__status=Payment.Status.PAID
            )
            |
            Q(
                course__price=0
            )
        )
        .values_list(
            "student_id",
            flat=True,
        )
        .distinct()
    )

    total_students = len(student_ids)

    # ======================================================
    # 2.4. XỬ LÝ FORM GỬI THÔNG BÁO
    # ======================================================

    if request.method == "POST":

        form = ClassNotificationForm(
            request.POST
        )

        if form.is_valid():

            # ==============================================
            # KIỂM TRA DANH SÁCH NGƯỜI NHẬN
            # ==============================================

            if total_students == 0:

                form.add_error(
                    None,
                    (
                        "Lớp chưa có học viên đủ "
                        "điều kiện nhận thông báo."
                    ),
                )

            else:

                # ==========================================
                # LẤY DỮ LIỆU FORM
                # ==========================================

                title = form.cleaned_data["title"]

                content = form.cleaned_data["message"]

                # ==========================================
                # TẠO MÃ ĐỢT GỬI
                # ==========================================

                batch_id = uuid.uuid4()

                # Mỗi lần gửi có một batch_id mới.
                #
                # Các thông báo gửi trong cùng một lần
                # sẽ sử dụng chung batch_id.
                #
                # Giữ nguyên cơ chế này để tương thích
                # với chức năng lịch sử thông báo.

                # ==========================================
                # TẠO DANH SÁCH THÔNG BÁO
                # ==========================================

                notifications = [
                    Notification(
                        recipient_id=student_id,
                        sender=teacher,
                        class_group=class_group,
                        title=title,
                        message=content,
                        batch_id=batch_id,
                    )
                    for student_id in student_ids
                ]

                # ==========================================
                # LƯU THÔNG BÁO VÀO DATABASE
                # ==========================================

                with transaction.atomic():

                    Notification.objects.bulk_create(
                        notifications
                    )

                # ==========================================
                # HIỂN THỊ THÔNG BÁO THÀNH CÔNG
                # ==========================================

                messages.success(
                    request,
                    (
                        f"Đã gửi thông báo thành công "
                        f"cho {total_students} học viên."
                    ),
                )

                # ==========================================
                # CHUYỂN VỀ DASHBOARD GIẢNG VIÊN
                # ==========================================

                return redirect(
                    "accounts:teacher_dashboard"
                )

    else:

        # ==================================================
        # HIỂN THỊ FORM KHI TRUY CẬP BẰNG GET
        # ==================================================

        form = ClassNotificationForm()

    # ======================================================
    # 2.5. HIỂN THỊ GIAO DIỆN GỬI THÔNG BÁO
    # ======================================================

    context = {
        "form": form,
        "class_group": class_group,
        "student_count": total_students,
    }

    return render(
        request,
        "accounts/gui_thong_bao_lop.html",
        context,
    )