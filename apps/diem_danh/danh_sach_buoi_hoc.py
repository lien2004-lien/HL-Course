from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, render

from apps.accounts.models import User
from apps.accounts.cong_giang_vien import base_context
from apps.courses.models import CourseClass, Schedule

from .models import DiemDanh


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    # Kiểm tra lớp đã bị đóng.

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể truy cập chức năng quản lý điểm danh."
        )

    # Kiểm tra sĩ số tối thiểu.

    if not lop_hoc.is_open:

        return (
            f"Lớp hiện có "
            f"{lop_hoc.student_count}/"
            f"{lop_hoc.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {lop_hoc.students_needed} "
            f"học viên để đủ điều kiện mở lớp. "
            f"Chưa thể quản lý điểm danh."
        )

    return None


# ==========================================================
# 2. DANH SÁCH BUỔI HỌC PHỤC VỤ ĐIỂM DANH
# ==========================================================

@login_required
def danh_sach_buoi_hoc(request, lop_hoc_id):

    # ======================================================
    # 2.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != User.Role.TEACHER:

        return HttpResponseForbidden(
            "Bạn không có quyền truy cập chức năng này."
        )

    # ======================================================
    # 2.2. LẤY THÔNG TIN LỚP HỌC
    # ======================================================

    lop_hoc = get_object_or_404(

        CourseClass.objects.select_related(
            "course",
            "teacher",
        ),

        pk=lop_hoc_id,
    )

    # ======================================================
    # 2.3. LẤY DANH SÁCH BUỔI HỌC
    # ======================================================

    danh_sach_buoi_hoc = Schedule.objects.filter(
        class_group=lop_hoc
    )

    # ======================================================
    # 2.4. KIỂM TRA QUYỀN PHỤ TRÁCH
    # ======================================================

    # Giảng viên phụ trách lớp được xem
    # toàn bộ buổi học của lớp.
    #
    # Giảng viên không phụ trách lớp chỉ được xem
    # những buổi học được phân công trực tiếp.

    if lop_hoc.teacher_id != request.user.id:

        danh_sach_buoi_hoc = (
            danh_sach_buoi_hoc.filter(
                teacher=request.user
            )
        )

        if not danh_sach_buoi_hoc.exists():

            return HttpResponseForbidden(
                "Bạn không được phân công giảng dạy lớp này."
            )

    # ======================================================
    # 2.5. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Chỉ cho phép quản lý điểm danh
    # khi lớp đã đủ sĩ số tối thiểu.
    #
    # Chặn cả trường hợp truy cập trực tiếp bằng URL.

    loi_mo_lop = kiem_tra_mo_lop(
        lop_hoc
    )

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 2.6. THỐNG KÊ ĐIỂM DANH THEO BUỔI HỌC
    # ======================================================

    danh_sach_buoi_hoc = list(

        danh_sach_buoi_hoc

        .select_related(
            "class_group",
            "teacher",
        )

        .annotate(

            so_hoc_vien_da_diem_danh=Count(
                "danh_sach_diem_danh",
                distinct=True,
            )

        )

        .order_by(
            "class_date",
            "start_time",
            "id",
        )

    )

    # ======================================================
    # 2.7. THỐNG KÊ TỔNG SỐ BUỔI HỌC
    # ======================================================

    tong_buoi = len(
        danh_sach_buoi_hoc
    )

    # Số buổi đã có kết quả điểm danh.

    da_diem_danh = sum(

        1
        for buoi in danh_sach_buoi_hoc

        if buoi.so_hoc_vien_da_diem_danh > 0

    )

    # Số buổi chưa có kết quả điểm danh.
    # Không tính buổi học đã bị hủy.

    chua_diem_danh = sum(

        1
        for buoi in danh_sach_buoi_hoc

        if buoi.so_hoc_vien_da_diem_danh == 0

        and buoi.status != Schedule.Status.CANCELLED

    )

    # ======================================================
    # 2.8. THỐNG KÊ CHUYÊN CẦN THEO HỌC VIÊN
    # ======================================================

    thong_ke_hoc_vien = (

        DiemDanh.objects

        .filter(

            lop_hoc=lop_hoc,

            buoi_hoc_id__in=[
                buoi.id
                for buoi in danh_sach_buoi_hoc
            ],

        )

        .values(

            "hoc_vien_id",

            "hoc_vien__first_name",

            "hoc_vien__last_name",

            "hoc_vien__username",

        )

        .annotate(

            # Tổng số lần được điểm danh.

            tong=Count("id"),

            # Số buổi có mặt.

            co_mat=Count(

                "id",

                filter=Q(
                    trang_thai=DiemDanh.TrangThai.CO_MAT
                ),

            ),

            # Số buổi vắng mặt.

            vang_mat=Count(

                "id",

                filter=Q(
                    trang_thai=DiemDanh.TrangThai.VANG_MAT
                ),

            ),

            # Số buổi đi muộn.

            di_muon=Count(

                "id",

                filter=Q(
                    trang_thai=DiemDanh.TrangThai.DI_MUON
                ),

            ),

            # Số buổi vắng có phép.

            co_phep=Count(

                "id",

                filter=Q(
                    trang_thai=DiemDanh.TrangThai.CO_PHEP
                ),

            ),

        )

        .order_by(
            "hoc_vien__username"
        )

    )

    # ======================================================
    # 2.9. CONTEXT CHO GIAO DIỆN HL-COURSE
    # ======================================================

    context = base_context(

        request,

        "attendance",

        "Quản lý điểm danh",
    )

    context.update({

        "lop_hoc": lop_hoc,

        "danh_sach_buoi_hoc": danh_sach_buoi_hoc,

        "tong_buoi": tong_buoi,

        "da_diem_danh": da_diem_danh,

        "chua_diem_danh": chua_diem_danh,

        "thong_ke_hoc_vien": thong_ke_hoc_vien,

    })

    # ======================================================
    # 2.10. HIỂN THỊ GIAO DIỆN
    # ======================================================

    return render(

        request,

        "diem_danh/danh_sach_buoi_hoc.html",

        context,
    )