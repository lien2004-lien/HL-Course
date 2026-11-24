
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import render

from apps.accounts.models import User
from apps.courses.models import CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


@login_required
def danh_sach_lop_diem_danh(request):
    """
    Hiển thị các lớp mà giảng viên đang phụ trách.
    Đếm số học viên đủ điều kiện tham gia điểm danh:
    - Khóa học miễn phí và đã được phân lớp.
    - Khóa học có phí và đã thanh toán thành công.
    """

    # 1. Chỉ cho phép giảng viên truy cập
    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền truy cập chức năng này."
        )

    # 2. Lấy các lớp do giảng viên phụ trách
    # Giảng viên có thể được gán trực tiếp vào lớp
    # hoặc được gán vào từng buổi học của lớp.
    danh_sach_lop = (
        CourseClass.objects.filter(
            Q(teacher=request.user)
            | Q(schedules__teacher=request.user)
        )
        .select_related("course", "teacher")
        .distinct()
        .order_by("course__title", "name")
    )

    # 3. Đếm số học viên đủ điều kiện điểm danh
    for lop in danh_sach_lop:
        lop.so_hoc_vien_diem_danh = (
            Enrollment.objects.filter(
                class_group=lop
            )
            .filter(
                Q(course__price=0)
                | Q(payment__status=Payment.Status.PAID)
            )
            .count()
        )

        # 4. Đếm số buổi học của lớp
        lop.so_buoi_hoc = lop.schedules.count()

    # 5. Gửi dữ liệu sang giao diện
    context = {
        "danh_sach_lop": danh_sach_lop,
    }

    return render(
        request,
        "diem_danh/danh_sach_lop.html",
        context,
    )
