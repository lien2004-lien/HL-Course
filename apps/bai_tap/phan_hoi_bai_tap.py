from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.courses.models import Course, CourseClass

from .models import BaiTap, BaiNop, PhanHoiBaiTap


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể gửi phản hồi bài tập."
        )

    if not lop_hoc.is_open:

        return (
            f"Lớp hiện có "
            f"{lop_hoc.student_count}/"
            f"{lop_hoc.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {lop_hoc.students_needed} "
            f"học viên để đủ điều kiện mở lớp. "
            f"Chưa thể gửi phản hồi bài tập."
        )

    return None


# ==========================================================
# 2. KIỂM TRA QUYỀN PHẢN HỒI
# ==========================================================

def kiem_tra_quyen_phan_hoi(user, bai_nop, lop_hoc):

    # Học viên chỉ được phản hồi bài nộp của mình.

    la_hoc_vien = (
        user.role == "student"
        and bai_nop.hoc_vien_id == user.id
    )

    # Giảng viên phải là người phụ trách lớp.

    la_giang_vien = (
        user.role == "teacher"
        and lop_hoc.teacher_id == user.id
    )

    return la_hoc_vien, la_giang_vien


# ==========================================================
# 3. CHUYỂN HƯỚNG SAU KHI PHẢN HỒI
# ==========================================================

def chuyen_huong_sau_phan_hoi(
    la_hoc_vien,
    bai_tap_id,
):

    if la_hoc_vien:

        return redirect(
            "accounts:student_dashboard"
        )

    return redirect(
        "bai_tap:danh_sach_bai_nop",
        bai_tap_id=bai_tap_id,
    )


# ==========================================================
# 4. GỬI PHẢN HỒI BÀI TẬP
# ==========================================================

@login_required
@require_POST
def gui_phan_hoi_bai_tap(request, bai_nop_id):

    # ======================================================
    # 4.1. LẤY THÔNG TIN BÀI NỘP
    # ======================================================

    bai_nop = get_object_or_404(

        BaiNop.objects.select_related(
            "hoc_vien",
            "bai_tap",
            "bai_tap__lop_hoc",
            "bai_tap__lop_hoc__course",
        ),

        id=bai_nop_id,
    )

    user = request.user

    bai_tap_id = bai_nop.bai_tap_id

    lop_hoc = bai_nop.bai_tap.lop_hoc

    # ======================================================
    # 4.2. KIỂM TRA QUYỀN PHẢN HỒI
    # ======================================================

    la_hoc_vien, la_giang_vien = (
        kiem_tra_quyen_phan_hoi(
            user,
            bai_nop,
            lop_hoc,
        )
    )

    if not (la_hoc_vien or la_giang_vien):

        return HttpResponseForbidden(
            "Bạn không có quyền phản hồi bài nộp này."
        )

    # ======================================================
    # 4.3. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    loi_mo_lop = kiem_tra_mo_lop(
        lop_hoc
    )

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 4.4. KIỂM TRA NỘI DUNG PHẢN HỒI
    # ======================================================

    noi_dung = request.POST.get(
        "noi_dung",
        "",
    ).strip()

    # Không cho phép nội dung rỗng.

    if not noi_dung:

        messages.error(
            request,
            "Vui lòng nhập nội dung phản hồi.",
        )

        return chuyen_huong_sau_phan_hoi(
            la_hoc_vien,
            bai_tap_id,
        )

    # Giới hạn tối đa 5000 ký tự.

    if len(noi_dung) > 5000:

        messages.error(
            request,
            (
                "Nội dung phản hồi không được "
                "quá 5000 ký tự."
            ),
        )

        return chuyen_huong_sau_phan_hoi(
            la_hoc_vien,
            bai_tap_id,
        )

    # ======================================================
    # 4.5. LƯU PHẢN HỒI TRONG TRANSACTION
    # ======================================================

    with transaction.atomic():

        # ==================================================
        # KHÓA KHÓA HỌC
        # ==================================================

        course_id = lop_hoc.course_id

        Course.objects.select_for_update().get(
            pk=course_id
        )

        # ==================================================
        # KHÓA VÀ ĐỌC LẠI LỚP HỌC
        # ==================================================

        lop_hoc = get_object_or_404(

            CourseClass.objects.select_for_update(),

            pk=lop_hoc.pk,

            course_id=course_id,
        )

        # ==================================================
        # KIỂM TRA LẠI ĐIỀU KIỆN MỞ LỚP
        # ==================================================

        loi_mo_lop = kiem_tra_mo_lop(
            lop_hoc
        )

        if loi_mo_lop:

            return HttpResponseForbidden(
                loi_mo_lop
            )

        # ==================================================
        # KHÓA VÀ ĐỌC LẠI BÀI TẬP
        # ==================================================

        bai_tap = get_object_or_404(

            BaiTap.objects.select_for_update(),

            pk=bai_tap_id,

            lop_hoc=lop_hoc,
        )

        # ==================================================
        # KHÓA VÀ ĐỌC LẠI BÀI NỘP
        # ==================================================

        bai_nop = get_object_or_404(

            BaiNop.objects.select_for_update(),

            pk=bai_nop_id,

            bai_tap=bai_tap,
        )

        # ==================================================
        # KIỂM TRA LẠI QUYỀN PHẢN HỒI
        # ==================================================

        la_hoc_vien, la_giang_vien = (
            kiem_tra_quyen_phan_hoi(
                user,
                bai_nop,
                lop_hoc,
            )
        )

        if not (la_hoc_vien or la_giang_vien):

            return HttpResponseForbidden(
                "Bạn không có quyền phản hồi bài nộp này."
            )

        # ==================================================
        # TẠO PHẢN HỒI BÀI TẬP
        # ==================================================

        PhanHoiBaiTap.objects.create(

            bai_nop=bai_nop,

            nguoi_gui=user,

            noi_dung=noi_dung,
        )

    # ======================================================
    # 4.6. THÔNG BÁO THÀNH CÔNG
    # ======================================================

    messages.success(
        request,
        "Đã gửi phản hồi thành công.",
    )

    # ======================================================
    # 4.7. CHUYỂN HƯỚNG THEO VAI TRÒ
    # ======================================================

    return chuyen_huong_sau_phan_hoi(
        la_hoc_vien,
        bai_tap_id,
    )