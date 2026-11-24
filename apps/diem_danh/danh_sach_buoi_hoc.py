from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import CourseClass, Schedule


@login_required
def danh_sach_buoi_hoc(request, lop_hoc_id):
    # Chỉ giảng viên mới được điểm danh
    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền truy cập chức năng này."
        )

    # Lấy lớp học
    lop_hoc = get_object_or_404(CourseClass, pk=lop_hoc_id)

    # Kiểm tra giảng viên có được phân công lớp này không
    duoc_phan_cong = (
        lop_hoc.teacher_id == request.user.id
        or lop_hoc.schedules.filter(teacher=request.user).exists()
    )

    if not duoc_phan_cong:
        return HttpResponseForbidden(
            "Bạn không được phân công giảng dạy lớp này."
        )

    # Lấy danh sách buổi học của lớp
    danh_sach_buoi_hoc = (
        Schedule.objects.filter(class_group=lop_hoc)
        .select_related("class_group", "teacher")
        .order_by("class_date", "start_time")
    )

    # Lấy ngày và giờ hiện tại theo múi giờ đang sử dụng
    ngay_hien_tai = timezone.localdate()
    gio_hien_tai = timezone.localtime().time()

    # Tính trạng thái hiển thị cho từng buổi học
    for buoi_hoc in danh_sach_buoi_hoc:
        if buoi_hoc.status == Schedule.Status.CANCELLED:
            trang_thai = "Đã hủy"

        elif buoi_hoc.status == Schedule.Status.COMPLETED:
            trang_thai = "Đã hoàn thành"

        elif not buoi_hoc.class_date:
            trang_thai = buoi_hoc.get_status_display()

        elif buoi_hoc.class_date < ngay_hien_tai:
            trang_thai = "Đã hoàn thành"

        elif buoi_hoc.class_date > ngay_hien_tai:
            trang_thai = "Sắp diễn ra"

        elif buoi_hoc.start_time and gio_hien_tai < buoi_hoc.start_time:
            trang_thai = "Sắp diễn ra"

        elif buoi_hoc.end_time and gio_hien_tai >= buoi_hoc.end_time:
            trang_thai = "Đã hoàn thành"

        else:
            trang_thai = "Đang diễn ra"

        # Lưu trạng thái hiển thị riêng, không thay đổi dữ liệu database
        buoi_hoc.__dict__["dashboard_status"] = trang_thai

    context = {
        "lop_hoc": lop_hoc,
        "danh_sach_buoi_hoc": danh_sach_buoi_hoc,
    }

    return render(
        request,
        "diem_danh/danh_sach_buoi_hoc.html",
        context
    )