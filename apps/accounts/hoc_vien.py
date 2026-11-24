
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Prefetch
from django.shortcuts import redirect, render

from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment
from apps.bai_tap.models import BaiTap, BaiNop


from apps.diem_danh.models import DiemDanh
from django.utils import timezone


@login_required
def student_dashboard(request):

    # Chỉ học viên mới được vào trang này
    if request.user.role != "student":
        return redirect("home")

    # Các khóa học đang mở để học viên đăng ký
    courses = Course.objects.filter(is_active=True)

    # Lấy bài tập và bài nộp của học viên hiện tại
    bai_tap_queryset = BaiTap.objects.filter(
        dang_hoat_dong=True
    ).prefetch_related(
        Prefetch(
            "cac_lan_nop",
            queryset=(
                BaiNop.objects
                .filter(hoc_vien=request.user)
                .prefetch_related("cac_phan_hoi__nguoi_gui")
            ),
            to_attr="bai_nop_cua_hoc_vien",
        )
    ).order_by("-ngay_tao")

    # Lấy khóa học đã đăng ký và đủ điều kiện tham gia
    my_enrollments = Enrollment.objects.filter(
        student=request.user,
    ).filter(
        Q(course__price__lte=0)
        | Q(payment__status=Payment.Status.PAID)
    ).select_related(
        "course",
        "class_group",
    ).prefetch_related(
        Prefetch(
            "class_group__danh_sach_bai_tap",
            queryset=bai_tap_queryset,
            to_attr="bai_tap_hien_thi",
        )
    ).order_by("-enrolled_at")

    # Lấy danh sách điểm danh của học viên
    danh_sach_diem_danh = DiemDanh.objects.filter(
        hoc_vien=request.user
    ).select_related(
        "buoi_hoc",
        "lop_hoc",
    ).order_by(
        "-buoi_hoc__class_date",
        "-buoi_hoc__start_time",
    )

    # Thống kê điểm danh
    tong_so_buoi = danh_sach_diem_danh.count()

    so_buoi_co_mat = danh_sach_diem_danh.filter(
        trang_thai=DiemDanh.TrangThai.CO_MAT
    ).count()

    so_buoi_vang = danh_sach_diem_danh.filter(
        trang_thai=DiemDanh.TrangThai.VANG_MAT
    ).count()

    so_buoi_di_muon = danh_sach_diem_danh.filter(
        trang_thai=DiemDanh.TrangThai.DI_MUON
    ).count()

    so_buoi_co_phep = danh_sach_diem_danh.filter(
        trang_thai=DiemDanh.TrangThai.CO_PHEP
    ).count()

    # Có mặt và đi muộn được tính là đã tham dự
    so_buoi_tham_du = so_buoi_co_mat + so_buoi_di_muon

    ty_le_tham_du = (
        round(so_buoi_tham_du / tong_so_buoi * 100, 2)
        if tong_so_buoi > 0 else 0
    )

    return render(
        request,
        "accounts/student_dashboard.html",
        {
            "courses": courses,
            "my_enrollments": my_enrollments,

            # Dữ liệu điểm danh
            "danh_sach_diem_danh": danh_sach_diem_danh,
            "tong_so_buoi": tong_so_buoi,
            "so_buoi_co_mat": so_buoi_co_mat,
            "so_buoi_vang": so_buoi_vang,
            "so_buoi_di_muon": so_buoi_di_muon,
            "so_buoi_co_phep": so_buoi_co_phep,
            "ty_le_tham_du": ty_le_tham_du,
        },
    )