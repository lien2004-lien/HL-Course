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

from apps.courses.models import Course, CourseClass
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
# 2. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def check_class_open(class_group):

    # Kiểm tra lớp đã bị đóng hay chưa.

    if not class_group.is_active:

        raise PermissionDenied(
            "Lớp học đã đóng. "
            "Không thể gửi thông báo."
        )

    # Kiểm tra sĩ số tối thiểu.

    if not class_group.is_open:

        raise PermissionDenied(
            f"Lớp {class_group.name} hiện có "
            f"{class_group.student_count}/"
            f"{class_group.min_students} "
            f"học viên đã thanh toán. "
            f"Chưa đủ sĩ số để mở lớp "
            f"và gửi thông báo."
        )


# ==========================================================
# 3. LẤY DANH SÁCH HỌC VIÊN NHẬN THÔNG BÁO
# ==========================================================

def get_eligible_student_ids(class_group):

    return list(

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
        .order_by()
        .values_list(
            "student_id",
            flat=True,
        )
        .distinct()

    )


# ==========================================================
# 4. GIẢNG VIÊN GỬI THÔNG BÁO CHO LỚP
# ==========================================================

@login_required
def send_class_notification(request, class_id):

    # ======================================================
    # 4.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != "teacher":

        raise PermissionDenied(
            "Chỉ giảng viên mới được gửi thông báo."
        )

    teacher = request.user

    # ======================================================
    # 4.2. KIỂM TRA LỚP THUỘC GIẢNG VIÊN
    # ======================================================

    class_group = get_object_or_404(
        CourseClass.objects.select_related(
            "course",
            "teacher",
        ),
        pk=class_id,
        teacher=teacher,
    )

    # ======================================================
    # 4.3. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Lớp phải chưa bị đóng và đủ sĩ số tối thiểu.
    #
    # Kiểm tra ngay khi truy cập trang để ngăn
    # giảng viên truy cập trực tiếp bằng URL.

    check_class_open(class_group)

    # ======================================================
    # 4.4. LẤY DANH SÁCH HỌC VIÊN ĐỦ ĐIỀU KIỆN
    # ======================================================

    student_ids = get_eligible_student_ids(
        class_group
    )

    total_students = len(student_ids)

    # ======================================================
    # 4.5. XỬ LÝ FORM GỬI THÔNG BÁO
    # ======================================================

    if request.method == "POST":

        form = ClassNotificationForm(
            request.POST
        )

        if form.is_valid():

            # ==============================================
            # KHÓA GIAO DỊCH VÀ KIỂM TRA LẠI LỚP
            # ==============================================

            with transaction.atomic():

                # Khóa khóa học trước, thống nhất
                # với thuật toán phân lớp tự động.

                Course.objects.select_for_update().get(
                    pk=class_group.course_id
                )

                # Đọc lại thông tin lớp từ database.

                class_group = get_object_or_404(

                    CourseClass.objects.select_for_update(),

                    pk=class_id,

                    teacher=teacher,

                    course_id=class_group.course_id,
                )

                # Kiểm tra lại điều kiện mở lớp
                # trước khi thực hiện gửi thông báo.

                check_class_open(class_group)

                # Cập nhật lại danh sách học viên
                # tại thời điểm gửi thông báo.

                student_ids = get_eligible_student_ids(
                    class_group
                )

                total_students = len(student_ids)

                # ==========================================
                # KIỂM TRA DANH SÁCH NGƯỜI NHẬN
                # ==========================================

                if total_students == 0:

                    form.add_error(
                        None,
                        (
                            "Lớp chưa có học viên đủ "
                            "điều kiện nhận thông báo."
                        ),
                    )

                else:

                    # ======================================
                    # LẤY DỮ LIỆU FORM
                    # ======================================

                    title = form.cleaned_data["title"]

                    content = form.cleaned_data["message"]

                    # ======================================
                    # TẠO MÃ ĐỢT GỬI
                    # ======================================

                    # Các thông báo trong cùng một lần gửi
                    # sử dụng chung batch_id.
                    #
                    # Giữ nguyên cơ chế lịch sử thông báo.

                    batch_id = uuid.uuid4()

                    # ======================================
                    # TẠO DANH SÁCH THÔNG BÁO
                    # ======================================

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

                    # ======================================
                    # LƯU THÔNG BÁO VÀO DATABASE
                    # ======================================

                    Notification.objects.bulk_create(
                        notifications
                    )

            # ==============================================
            # THÔNG BÁO KẾT QUẢ
            # ==============================================

            if total_students > 0:

                messages.success(
                    request,
                    (
                        f"Đã gửi thông báo thành công "
                        f"cho {total_students} học viên."
                    ),
                )

                return redirect(
                    "accounts:teacher_dashboard"
                )

    else:

        # ==================================================
        # HIỂN THỊ FORM KHI TRUY CẬP BẰNG GET
        # ==================================================

        form = ClassNotificationForm()

    # ======================================================
    # 4.6. HIỂN THỊ GIAO DIỆN GỬI THÔNG BÁO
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