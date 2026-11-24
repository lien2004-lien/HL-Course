from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render

from apps.accounts.models import User
from .models import DiemDanh


@login_required
def lich_su_diem_danh(request):

    if request.user.role != User.Role.STUDENT:
        return HttpResponseForbidden(
            "Chỉ học viên mới được xem lịch sử điểm danh."
        )

    danh_sach_diem_danh = (
        DiemDanh.objects
        .filter(hoc_vien=request.user)
        .select_related(
            "buoi_hoc",
            "lop_hoc",
            "lop_hoc__course",
        )
        .order_by(
            "-buoi_hoc__class_date",
            "-buoi_hoc__start_time",
        )
    )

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

    # Tỷ lệ tham dự: có mặt và đi muộn đều được tính là đã tham dự
    so_buoi_tham_du = so_buoi_co_mat + so_buoi_di_muon

    ty_le_tham_du = (
        round(so_buoi_tham_du / tong_so_buoi * 100, 2)
        if tong_so_buoi > 0 else 0
    )

    context = {
        "danh_sach_diem_danh": danh_sach_diem_danh,
        "tong_so_buoi": tong_so_buoi,
        "so_buoi_co_mat": so_buoi_co_mat,
        "so_buoi_vang": so_buoi_vang,
        "so_buoi_di_muon": so_buoi_di_muon,
        "so_buoi_co_phep": so_buoi_co_phep,
        "ty_le_tham_du": ty_le_tham_du,
    }

    return render(
        request,
        "diem_danh/lich_su_diem_danh.html",
        context,
    )