
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden, Http404
from django.shortcuts import render, redirect
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.courses.models import Schedule
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment
from .models import DiemDanh


@login_required
def diem_danh_buoi_hoc(request, buoi_hoc_id):
    """
    Hiển thị danh sách học viên của một buổi học.
    Giảng viên chọn trạng thái và lưu điểm danh một lần.
    """

    # 1. Kiểm tra quyền truy cập
    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền thực hiện điểm danh."
        )

    # 2. Lấy thông tin buổi học
    try:
        buoi_hoc = Schedule.objects.select_related(
            "class_group",
            "class_group__course",
            "teacher",
            "class_group__teacher",
        ).get(pk=buoi_hoc_id)
    except Schedule.DoesNotExist:
        raise Http404("Không tìm thấy buổi học.")

    lop_hoc = buoi_hoc.class_group

    # 3. Kiểm tra giảng viên có phụ trách buổi học hoặc lớp học không
    if (
        buoi_hoc.teacher_id != request.user.id
        and lop_hoc.teacher_id != request.user.id
    ):
        return HttpResponseForbidden(
            "Bạn không được phân công phụ trách buổi học này."
        )

    # 4. Không cho điểm danh buổi học đã hủy
    if buoi_hoc.status == Schedule.Status.CANCELLED:
        return HttpResponseForbidden(
            "Không thể điểm danh buổi học đã bị hủy."
        )

    # 5. Lấy danh sách học viên đủ điều kiện
    # Khóa miễn phí: chỉ cần đã được phân lớp.
    # Khóa có phí: phải thanh toán thành công.
    danh_sach_dang_ky = (
        Enrollment.objects.filter(
            class_group=lop_hoc
        )
        .filter(
            Q(course__price=0)
            | Q(payment__status=Payment.Status.PAID)
        )
        .select_related("student", "course")
        .order_by("student__username")
    )

    danh_sach_hoc_vien = [
        dang_ky.student
        for dang_ky in danh_sach_dang_ky
    ]

    # 6. Lấy các bản ghi điểm danh đã tồn tại
    cac_ban_ghi = DiemDanh.objects.filter(
        buoi_hoc=buoi_hoc,
        hoc_vien__in=danh_sach_hoc_vien,
    )

    diem_danh_da_luu = {
        ban_ghi.hoc_vien_id: ban_ghi
        for ban_ghi in cac_ban_ghi
    }

    thong_bao = ""
    loi = ""

    # 7. Xử lý khi giảng viên bấm Lưu điểm danh
    if request.method == "POST":

        du_lieu_diem_danh = []

        # Kiểm tra toàn bộ trạng thái trước khi lưu
        for hoc_vien in danh_sach_hoc_vien:

            trang_thai = request.POST.get(
                f"trang_thai_{hoc_vien.id}",
                "",
            )

            ghi_chu = request.POST.get(
                f"ghi_chu_{hoc_vien.id}",
                "",
            ).strip()

            cac_trang_thai_hop_le = [
                lua_chon[0]
                for lua_chon in DiemDanh.TrangThai.choices
            ]

            if trang_thai not in cac_trang_thai_hop_le:
                loi = (
                    f"Vui lòng chọn trạng thái điểm danh "
                    f"cho học viên {hoc_vien.username}."
                )
                break

            du_lieu_diem_danh.append({
                "hoc_vien": hoc_vien,
                "trang_thai": trang_thai,
                "ghi_chu": ghi_chu,
            })

        # Chỉ lưu khi tất cả học viên đã có trạng thái hợp lệ
        if not loi:
            try:
                with transaction.atomic():

                    for du_lieu in du_lieu_diem_danh:

                        hoc_vien = du_lieu["hoc_vien"]

                        ban_ghi = diem_danh_da_luu.get(
                            hoc_vien.id
                        )

                        if ban_ghi is None:
                            ban_ghi = DiemDanh(
                                buoi_hoc=buoi_hoc,
                                lop_hoc=lop_hoc,
                                hoc_vien=hoc_vien,
                            )

                        ban_ghi.trang_thai = du_lieu["trang_thai"]
                        ban_ghi.ghi_chu = du_lieu["ghi_chu"]
                        ban_ghi.nguoi_diem_danh = request.user

                        # Kiểm tra các quy tắc trong model
                        ban_ghi.full_clean()

                        ban_ghi.save()

                # Lưu thành công, chuyển về trang điểm danh
                return redirect(
                    "diem_danh:diem_danh_buoi_hoc",
                    buoi_hoc_id=buoi_hoc.id,
                )

            except ValidationError as e:
                loi = str(e)

    # 8. Chuẩn bị dữ liệu cho giao diện
    danh_sach_hien_thi = []

    for hoc_vien in danh_sach_hoc_vien:

        ban_ghi = diem_danh_da_luu.get(hoc_vien.id)

        danh_sach_hien_thi.append({
            "hoc_vien": hoc_vien,
            "ban_ghi": ban_ghi,
            "trang_thai_hien_tai": (
                ban_ghi.trang_thai
                if ban_ghi
                else DiemDanh.TrangThai.CO_MAT
            ),
            "ghi_chu_hien_tai": (
                ban_ghi.ghi_chu
                if ban_ghi
                else ""
            ),
        })

    context = {
        "buoi_hoc": buoi_hoc,
        "lop_hoc": lop_hoc,
        "danh_sach_hoc_vien": danh_sach_hien_thi,
        "cac_trang_thai": DiemDanh.TrangThai.choices,
        "thong_bao": thong_bao,
        "loi": loi,
    }

    return render(
        request,
        "diem_danh/diem_danh_buoi_hoc.html",
        context,
    )
