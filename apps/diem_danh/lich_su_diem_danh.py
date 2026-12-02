from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Q
from django.http import HttpResponseForbidden
from django.shortcuts import render

from apps.accounts.models import User
from apps.courses.models import CourseClass
from apps.payments.models import Payment

from .models import DiemDanh


# ==========================================================
# 1. LẤY DANH SÁCH LỚP ĐỦ ĐIỀU KIỆN MỞ
# ==========================================================

def lay_danh_sach_lop_da_mo():

    return (
        CourseClass.objects
        .filter(
            is_active=True,
        )
        .annotate(
            paid_student_count=Count(
                "enrollments",
                filter=Q(
                    enrollments__payment__status=Payment.Status.PAID
                ),
                distinct=True,
            )
        )
        .filter(
            paid_student_count__gte=F("min_students")
        )
        .order_by()
        .values_list("id", flat=True)
    )


# ==========================================================
# 2. HỌC VIÊN XEM LỊCH SỬ ĐIỂM DANH
# ==========================================================

@login_required
def lich_su_diem_danh(request):

    # ======================================================
    # 2.1. KIỂM TRA QUYỀN HỌC VIÊN
    # ======================================================

    if request.user.role != User.Role.STUDENT:

        return HttpResponseForbidden(
            "Chỉ học viên mới được xem lịch sử điểm danh."
        )

    # ======================================================
    # 2.2. LẤY DANH SÁCH LỚP ĐÃ MỞ
    # ======================================================

    danh_sach_lop_da_mo = (
        lay_danh_sach_lop_da_mo()
    )

    # ======================================================
    # 2.3. LẤY LỊCH SỬ ĐIỂM DANH CỦA HỌC VIÊN
    # ======================================================

    # Chỉ hiển thị kết quả điểm danh của:
    # - Học viên đang đăng nhập.
    # - Lớp đang hoạt động.
    # - Lớp đã đủ sĩ số tối thiểu.

    danh_sach_diem_danh = (

        DiemDanh.objects

        .filter(
            hoc_vien=request.user,
            lop_hoc_id__in=danh_sach_lop_da_mo,
        )

        .select_related(
            "buoi_hoc",
            "lop_hoc",
            "lop_hoc__course",
        )

        .order_by(
            "-buoi_hoc__class_date",
            "-buoi_hoc__start_time",
            "-id",
        )

    )

    # ======================================================
    # 2.4. THỐNG KÊ KẾT QUẢ ĐIỂM DANH
    # ======================================================

    thong_ke = danh_sach_diem_danh.aggregate(

        tong_so_buoi=Count("id"),

        so_buoi_co_mat=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.CO_MAT
            ),
        ),

        so_buoi_vang=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.VANG_MAT
            ),
        ),

        so_buoi_di_muon=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.DI_MUON
            ),
        ),

        so_buoi_co_phep=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.CO_PHEP
            ),
        ),

    )

    # ======================================================
    # 2.5. LẤY SỐ LIỆU THỐNG KÊ
    # ======================================================

    tong_so_buoi = thong_ke["tong_so_buoi"]

    so_buoi_co_mat = thong_ke["so_buoi_co_mat"]

    so_buoi_vang = thong_ke["so_buoi_vang"]

    so_buoi_di_muon = thong_ke["so_buoi_di_muon"]

    so_buoi_co_phep = thong_ke["so_buoi_co_phep"]

    # ======================================================
    # 2.6. TÍNH TỶ LỆ THAM DỰ
    # ======================================================

    # Có mặt và đi muộn đều được tính
    # là đã tham dự buổi học.

    so_buoi_tham_du = (
        so_buoi_co_mat
        + so_buoi_di_muon
    )

    ty_le_tham_du = (

        round(
            so_buoi_tham_du / tong_so_buoi * 100,
            2,
        )

        if tong_so_buoi > 0

        else 0

    )

    # ======================================================
    # 2.7. CONTEXT CHO GIAO DIỆN
    # ======================================================

    context = {

        "danh_sach_diem_danh": (
            danh_sach_diem_danh
        ),

        "tong_so_buoi": tong_so_buoi,

        "so_buoi_co_mat": so_buoi_co_mat,

        "so_buoi_vang": so_buoi_vang,

        "so_buoi_di_muon": so_buoi_di_muon,

        "so_buoi_co_phep": so_buoi_co_phep,

        "ty_le_tham_du": ty_le_tham_du,

    }

    # ======================================================
    # 2.8. HIỂN THỊ LỊCH SỬ ĐIỂM DANH
    # ======================================================

    return render(

        request,

        "diem_danh/lich_su_diem_danh.html",

        context,
    )