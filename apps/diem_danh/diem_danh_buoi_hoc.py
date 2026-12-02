from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.accounts.cong_giang_vien import base_context
from apps.courses.models import Course, CourseClass, Schedule
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment

from .models import DiemDanh


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể thực hiện điểm danh."
        )

    if not lop_hoc.is_open:

        return (
            f"Lớp hiện có "
            f"{lop_hoc.student_count}/"
            f"{lop_hoc.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {lop_hoc.students_needed} "
            f"học viên để đủ điều kiện mở lớp. "
            f"Chưa thể thực hiện điểm danh."
        )

    return None


# ==========================================================
# 2. KIỂM TRA QUYỀN PHỤ TRÁCH BUỔI HỌC
# ==========================================================

def kiem_tra_quyen_diem_danh(
    user,
    buoi_hoc,
    lop_hoc,
):

    return (
        user.role == User.Role.TEACHER
        and (
            buoi_hoc.teacher_id == user.id
            or lop_hoc.teacher_id == user.id
        )
    )


# ==========================================================
# 3. LẤY DANH SÁCH HỌC VIÊN ĐỦ ĐIỀU KIỆN
# ==========================================================

def lay_danh_sach_hoc_vien(lop_hoc):

    # Khóa miễn phí: chỉ cần đã được phân lớp.
    # Khóa có phí: phải thanh toán thành công.

    danh_sach_dang_ky = (
        Enrollment.objects
        .filter(
            class_group=lop_hoc
        )
        .filter(
            Q(course__price=0)
            |
            Q(payment__status=Payment.Status.PAID)
        )
        .select_related(
            "student",
            "course",
        )
        .order_by(
            "student__username",
            "student_id",
        )
        .distinct()
    )

    # Tránh trùng học viên trong danh sách.

    danh_sach = {}

    for dang_ky in danh_sach_dang_ky:

        danh_sach[dang_ky.student_id] = (
            dang_ky.student
        )

    return list(
        danh_sach.values()
    )


# ==========================================================
# 4. LẤY KẾT QUẢ ĐIỂM DANH ĐÃ LƯU
# ==========================================================

def lay_diem_danh_da_luu(
    buoi_hoc,
    danh_sach_hoc_vien,
):

    cac_ban_ghi = DiemDanh.objects.filter(

        buoi_hoc=buoi_hoc,

        hoc_vien__in=danh_sach_hoc_vien,
    )

    return {
        ban_ghi.hoc_vien_id: ban_ghi
        for ban_ghi in cac_ban_ghi
    }


# ==========================================================
# 5. THỰC HIỆN VÀ CHỈNH SỬA ĐIỂM DANH
# ==========================================================

@login_required
def diem_danh_buoi_hoc(request, buoi_hoc_id):

    """
    Hiển thị danh sách học viên của một buổi học.

    Cho phép giảng viên thực hiện và chỉnh sửa
    điểm danh khi lớp đã đủ điều kiện mở.

    Sau khi lưu thành công, chuyển sang
    trang kết quả điểm danh.
    """

    # ======================================================
    # 5.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != User.Role.TEACHER:

        return HttpResponseForbidden(
            "Bạn không có quyền thực hiện điểm danh."
        )

    # ======================================================
    # 5.2. LẤY THÔNG TIN BUỔI HỌC
    # ======================================================

    buoi_hoc = get_object_or_404(

        Schedule.objects.select_related(
            "class_group",
            "class_group__course",
            "teacher",
            "class_group__teacher",
        ),

        pk=buoi_hoc_id,
    )

    lop_hoc = buoi_hoc.class_group

    # ======================================================
    # 5.3. KIỂM TRA QUYỀN PHỤ TRÁCH
    # ======================================================

    if not kiem_tra_quyen_diem_danh(

        request.user,

        buoi_hoc,

        lop_hoc,

    ):

        return HttpResponseForbidden(
            (
                "Bạn không được phân công "
                "phụ trách buổi học này."
            )
        )

    # ======================================================
    # 5.4. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Kiểm tra cả GET và POST.
    #
    # Ngăn giảng viên truy cập trực tiếp
    # đường dẫn điểm danh khi lớp chưa mở.

    loi_mo_lop = kiem_tra_mo_lop(
        lop_hoc
    )

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 5.5. KIỂM TRA TRẠNG THÁI BUỔI HỌC
    # ======================================================

    if buoi_hoc.status == Schedule.Status.CANCELLED:

        return HttpResponseForbidden(
            "Không thể điểm danh buổi học đã bị hủy."
        )

    # ======================================================
    # 5.6. LẤY DANH SÁCH HỌC VIÊN
    # ======================================================

    danh_sach_hoc_vien = (
        lay_danh_sach_hoc_vien(
            lop_hoc
        )
    )

    # ======================================================
    # 5.7. LẤY KẾT QUẢ ĐIỂM DANH ĐÃ LƯU
    # ======================================================

    diem_danh_da_luu = (
        lay_diem_danh_da_luu(
            buoi_hoc,
            danh_sach_hoc_vien,
        )
    )

    da_diem_danh = bool(
        diem_danh_da_luu
    )

    thong_bao = ""

    loi = ""

    cac_trang_thai_hop_le = {
        lua_chon[0]
        for lua_chon in DiemDanh.TrangThai.choices
    }

    # ======================================================
    # 5.8. XỬ LÝ LƯU ĐIỂM DANH
    # ======================================================

    if request.method == "POST":

        try:

            with transaction.atomic():

                # ==========================================
                # KHÓA KHÓA HỌC
                # ==========================================

                course_id = lop_hoc.course_id

                Course.objects.select_for_update().get(
                    pk=course_id
                )

                # ==========================================
                # KHÓA VÀ ĐỌC LẠI LỚP HỌC
                # ==========================================

                lop_hoc = get_object_or_404(

                    CourseClass.objects.select_for_update(),

                    pk=lop_hoc.pk,

                    course_id=course_id,
                )

                # ==========================================
                # KHÓA VÀ ĐỌC LẠI BUỔI HỌC
                # ==========================================

                buoi_hoc = get_object_or_404(

                    Schedule.objects.select_for_update(),

                    pk=buoi_hoc_id,

                    class_group=lop_hoc,
                )

                # ==========================================
                # KIỂM TRA LẠI QUYỀN PHỤ TRÁCH
                # ==========================================

                if not kiem_tra_quyen_diem_danh(

                    request.user,

                    buoi_hoc,

                    lop_hoc,

                ):

                    return HttpResponseForbidden(
                        (
                            "Bạn không có quyền "
                            "điểm danh buổi học này."
                        )
                    )

                # ==========================================
                # KIỂM TRA LẠI ĐIỀU KIỆN MỞ LỚP
                # ==========================================

                loi_mo_lop = kiem_tra_mo_lop(
                    lop_hoc
                )

                if loi_mo_lop:

                    return HttpResponseForbidden(
                        loi_mo_lop
                    )

                # ==========================================
                # KIỂM TRA LẠI TRẠNG THÁI BUỔI HỌC
                # ==========================================

                if (
                    buoi_hoc.status
                    == Schedule.Status.CANCELLED
                ):

                    return HttpResponseForbidden(
                        "Buổi học đã bị hủy."
                    )

                # ==========================================
                # LẤY LẠI DANH SÁCH HỌC VIÊN
                # ==========================================

                danh_sach_hoc_vien = (
                    lay_danh_sach_hoc_vien(
                        lop_hoc
                    )
                )

                if not danh_sach_hoc_vien:

                    raise ValidationError(
                        (
                            "Lớp học chưa có học viên "
                            "đủ điều kiện điểm danh."
                        )
                    )

                # ==========================================
                # KIỂM TRA DANH SÁCH HỌC VIÊN
                # ==========================================

                # Lấy danh sách ID học viên từ form.

                hoc_vien_da_gui = set()

                for ten_truong in request.POST.keys():

                    if ten_truong.startswith(
                        "trang_thai_"
                    ):

                        hoc_vien_id = ten_truong[
                            len("trang_thai_"):
                        ]

                        if hoc_vien_id.isdigit():

                            hoc_vien_da_gui.add(
                                int(hoc_vien_id)
                            )

                # Lấy danh sách ID học viên hiện tại.

                hoc_vien_hien_tai = {
                    hoc_vien.id
                    for hoc_vien
                    in danh_sach_hoc_vien
                }

                # Nếu sĩ số thay đổi trong lúc
                # giảng viên đang mở trang điểm danh,
                # yêu cầu kiểm tra lại danh sách.

                if (
                    hoc_vien_da_gui
                    != hoc_vien_hien_tai
                ):

                    raise ValidationError(
                        (
                            "Danh sách học viên đã thay đổi "
                            "hoặc chưa được gửi đầy đủ. "
                            "Vui lòng kiểm tra lại danh sách "
                            "và thực hiện điểm danh."
                        )
                    )

                # ==========================================
                # KIỂM TRA TOÀN BỘ DỮ LIỆU
                # ==========================================

                du_lieu_diem_danh = []

                for hoc_vien in danh_sach_hoc_vien:

                    trang_thai = request.POST.get(

                        f"trang_thai_{hoc_vien.id}",

                        "",
                    )

                    ghi_chu = request.POST.get(

                        f"ghi_chu_{hoc_vien.id}",

                        "",

                    ).strip()

                    # Kiểm tra trạng thái hợp lệ.

                    if (
                        trang_thai
                        not in cac_trang_thai_hop_le
                    ):

                        ten_hoc_vien = (
                            hoc_vien.get_full_name()
                            or hoc_vien.username
                        )

                        raise ValidationError(
                            (
                                f"Vui lòng chọn trạng thái "
                                f"điểm danh cho học viên "
                                f"{ten_hoc_vien}."
                            )
                        )

                    du_lieu_diem_danh.append({

                        "hoc_vien": hoc_vien,

                        "trang_thai": trang_thai,

                        "ghi_chu": ghi_chu,

                    })

                # ==========================================
                # LƯU KẾT QUẢ ĐIỂM DANH
                # ==========================================

                for du_lieu in du_lieu_diem_danh:

                    hoc_vien = du_lieu["hoc_vien"]

                    # Khóa bản ghi điểm danh hiện tại.

                    ban_ghi = (

                        DiemDanh.objects
                        .select_for_update()
                        .filter(

                            buoi_hoc=buoi_hoc,

                            hoc_vien=hoc_vien,

                        )
                        .first()

                    )

                    # Nếu chưa điểm danh thì tạo mới.

                    if ban_ghi is None:

                        ban_ghi = DiemDanh(

                            buoi_hoc=buoi_hoc,

                            lop_hoc=lop_hoc,

                            hoc_vien=hoc_vien,
                        )

                    # Nếu đã điểm danh thì cập nhật.

                    ban_ghi.trang_thai = (
                        du_lieu["trang_thai"]
                    )

                    ban_ghi.ghi_chu = (
                        du_lieu["ghi_chu"]
                    )

                    ban_ghi.nguoi_diem_danh = (
                        request.user
                    )

                    # Kiểm tra quy tắc trong model.

                    ban_ghi.full_clean()

                    # Lưu bản ghi.

                    ban_ghi.save()

            # ==============================================
            # THÔNG BÁO LƯU THÀNH CÔNG
            # ==============================================

            messages.success(

                request,

                (
                    f"Đã lưu điểm danh thành công "
                    f"cho {len(du_lieu_diem_danh)} học viên."
                ),
            )

            # Chuyển sang trang kết quả điểm danh.

            return redirect(

                "diem_danh:ket_qua_diem_danh",

                buoi_hoc_id=buoi_hoc.id,
            )

        # ==================================================
        # XỬ LÝ LỖI VALIDATION
        # ==================================================

        except ValidationError as exc:

            loi = " ".join(
                exc.messages
            )

            # Đọc lại dữ liệu sau khi transaction
            # đã được rollback.

            buoi_hoc = get_object_or_404(

                Schedule.objects.select_related(
                    "class_group",
                    "class_group__course",
                    "teacher",
                    "class_group__teacher",
                ),

                pk=buoi_hoc_id,
            )

            lop_hoc = buoi_hoc.class_group

            if not kiem_tra_quyen_diem_danh(
                request.user,
                buoi_hoc,
                lop_hoc,
            ):

                return HttpResponseForbidden(
                    "Bạn không có quyền điểm danh buổi học này."
                )

            loi_mo_lop = kiem_tra_mo_lop(
                lop_hoc
            )

            if loi_mo_lop:

                return HttpResponseForbidden(
                    loi_mo_lop
                )

            if buoi_hoc.status == Schedule.Status.CANCELLED:

                return HttpResponseForbidden(
                    "Buổi học đã bị hủy."
                )

            danh_sach_hoc_vien = (
                lay_danh_sach_hoc_vien(
                    lop_hoc
                )
            )

            diem_danh_da_luu = (
                lay_diem_danh_da_luu(
                    buoi_hoc,
                    danh_sach_hoc_vien,
                )
            )

            da_diem_danh = bool(
                diem_danh_da_luu
            )

    # ======================================================
    # 5.9. CHUẨN BỊ DỮ LIỆU HIỂN THỊ
    # ======================================================

    danh_sach_hien_thi = []

    for hoc_vien in danh_sach_hoc_vien:

        ban_ghi = diem_danh_da_luu.get(
            hoc_vien.id
        )

        # Lấy trạng thái đã lưu.
        # Mặc định là có mặt nếu chưa điểm danh.

        trang_thai_hien_tai = (

            ban_ghi.trang_thai

            if ban_ghi

            else DiemDanh.TrangThai.CO_MAT

        )

        ghi_chu_hien_tai = (

            ban_ghi.ghi_chu

            if ban_ghi

            else ""

        )

        # ==================================================
        # GIỮ LẠI DỮ LIỆU VỪA NHẬP
        # ==================================================

        # Nếu lưu thất bại thì giữ lại dữ liệu
        # giảng viên vừa nhập trên giao diện.

        if request.method == "POST":

            trang_thai_da_nhap = request.POST.get(

                f"trang_thai_{hoc_vien.id}",

                "",
            )

            if (
                trang_thai_da_nhap
                in cac_trang_thai_hop_le
            ):

                trang_thai_hien_tai = (
                    trang_thai_da_nhap
                )

            ghi_chu_hien_tai = request.POST.get(

                f"ghi_chu_{hoc_vien.id}",

                ghi_chu_hien_tai,
            )

        # ==================================================
        # THÊM HỌC VIÊN VÀO DANH SÁCH HIỂN THỊ
        # ==================================================

        danh_sach_hien_thi.append({

            "hoc_vien": hoc_vien,

            "ban_ghi": ban_ghi,

            "trang_thai_hien_tai": (
                trang_thai_hien_tai
            ),

            "ghi_chu_hien_tai": (
                ghi_chu_hien_tai
            ),

        })

    # ======================================================
    # 5.10. TIÊU ĐỀ TRANG
    # ======================================================

    page_title = (

        "Chỉnh sửa điểm danh"

        if da_diem_danh

        else "Điểm danh học viên"

    )

    # ======================================================
    # 5.11. CONTEXT CHO GIAO DIỆN HL-COURSE
    # ======================================================

    context = base_context(

        request,

        "attendance",

        page_title,
    )

    context.update({

        "buoi_hoc": buoi_hoc,

        "lop_hoc": lop_hoc,

        "danh_sach_hoc_vien": (
            danh_sach_hien_thi
        ),

        "cac_trang_thai": (
            DiemDanh.TrangThai.choices
        ),

        "tong_hoc_vien": len(
            danh_sach_hien_thi
        ),

        "da_diem_danh": da_diem_danh,

        "thong_bao": thong_bao,

        "loi": loi,

    })

    # ======================================================
    # 5.12. HIỂN THỊ GIAO DIỆN
    # ======================================================

    return render(

        request,

        "diem_danh/diem_danh_buoi_hoc.html",

        context,
    )