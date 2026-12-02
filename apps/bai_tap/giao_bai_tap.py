from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass

from .forms import BaiTapForm


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    # Kiểm tra lớp đã bị đóng.

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể giao bài tập."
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
            f"Chưa thể giao bài tập."
        )

    return None


# ==========================================================
# 2. GIẢNG VIÊN GIAO BÀI TẬP
# ==========================================================

@login_required
def giao_bai_tap(request, lop_hoc_id):

    # ======================================================
    # 2.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != User.Role.TEACHER:

        return HttpResponseForbidden(
            "Bạn không có quyền giao bài tập."
        )

    # ======================================================
    # 2.2. LẤY LỚP HỌC
    # ======================================================

    # Chỉ giảng viên phụ trách lớp
    # mới được phép giao bài tập.

    lop_hoc = get_object_or_404(
        CourseClass.objects.select_related(
            "course",
            "teacher",
        ),
        pk=lop_hoc_id,
        teacher=request.user,
    )

    # ======================================================
    # 2.3. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Kiểm tra cả khi truy cập GET và POST.
    # Ngăn truy cập trực tiếp bằng URL.

    loi_mo_lop = kiem_tra_mo_lop(lop_hoc)

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 2.4. XỬ LÝ FORM GIAO BÀI TẬP
    # ======================================================

    if request.method == "POST":

        form = BaiTapForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():

            try:

                with transaction.atomic():

                    # ======================================
                    # KHÓA KHÓA HỌC
                    # ======================================

                    course_id = lop_hoc.course_id

                    Course.objects.select_for_update().get(
                        pk=course_id
                    )

                    # ======================================
                    # KHÓA VÀ ĐỌC LẠI LỚP HỌC
                    # ======================================

                    lop_hoc = get_object_or_404(
                        CourseClass.objects.select_for_update(),
                        pk=lop_hoc_id,
                        course_id=course_id,
                        teacher=request.user,
                    )

                    # ======================================
                    # KIỂM TRA LẠI ĐIỀU KIỆN MỞ LỚP
                    # ======================================

                    loi_mo_lop = kiem_tra_mo_lop(
                        lop_hoc
                    )

                    if loi_mo_lop:

                        return HttpResponseForbidden(
                            loi_mo_lop
                        )

                    # ======================================
                    # KHỞI TẠO BÀI TẬP
                    # ======================================

                    bai_tap = form.save(
                        commit=False
                    )

                    bai_tap.lop_hoc = lop_hoc

                    bai_tap.giang_vien = request.user

                    # ======================================
                    # KIỂM TRA DỮ LIỆU BÀI TẬP
                    # ======================================

                    bai_tap.full_clean()

                    # ======================================
                    # LƯU BÀI TẬP
                    # ======================================

                    bai_tap.save()

            except ValidationError as exc:

                form.add_error(
                    None,
                    " ".join(exc.messages),
                )

            else:

                messages.success(
                    request,
                    "Giao bài tập thành công.",
                )

                return redirect(
                    "bai_tap:giao_bai_tap",
                    lop_hoc_id=lop_hoc.id,
                )

    else:

        form = BaiTapForm()

    # ======================================================
    # 2.5. LẤY DANH SÁCH BÀI TẬP CỦA LỚP
    # ======================================================

    danh_sach_bai_tap = (
        lop_hoc.danh_sach_bai_tap.all()
    )

    # ======================================================
    # 2.6. DỮ LIỆU HIỂN THỊ GIAO DIỆN
    # ======================================================

    context = {

        "lop_hoc": lop_hoc,

        "form": form,

        "danh_sach_bai_tap": danh_sach_bai_tap,

    }

    return render(
        request,
        "bai_tap/giao_bai_tap.html",
        context,
    )