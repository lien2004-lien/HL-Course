import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment

from .models import BaiTap, BaiNop
from .forms import BaiNopForm


logger = logging.getLogger(__name__)


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể nộp bài tập."
        )

    if not lop_hoc.is_open:

        return (
            f"Lớp hiện có "
            f"{lop_hoc.student_count}/"
            f"{lop_hoc.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {lop_hoc.students_needed} "
            f"học viên để đủ điều kiện mở lớp. "
            f"Bạn chưa thể nộp bài tập."
        )

    return None


# ==========================================================
# 2. KIỂM TRA ĐIỀU KIỆN HỌC VIÊN
# ==========================================================

def kiem_tra_dieu_kien_hoc_vien(hoc_vien, lop_hoc):

    return (
        Enrollment.objects
        .filter(
            student=hoc_vien,
            class_group=lop_hoc,
        )
        .filter(
            Q(course__price__lte=0)
            |
            Q(payment__status=Payment.Status.PAID)
        )
        .exists()
    )


# ==========================================================
# 3. KIỂM TRA BÀI NỘP ĐÃ ĐƯỢC CHẤM
# ==========================================================

def kiem_tra_da_cham(bai_nop):

    return bool(
        bai_nop
        and (
            bai_nop.diem is not None
            or bai_nop.thoi_gian_cham is not None
        )
    )


# ==========================================================
# 4. XÓA TỆP BÀI LÀM CŨ
# ==========================================================

def xoa_file_cu(ten_file):

    if not ten_file:
        return

    try:

        default_storage.delete(
            ten_file
        )

    except Exception:

        logger.exception(
            "Không thể xóa tệp bài làm cũ: %s",
            ten_file,
        )


# ==========================================================
# 5. HỌC VIÊN NỘP BÀI TẬP
# ==========================================================

@login_required
def nop_bai(request, bai_tap_id):

    # ======================================================
    # 5.1. KIỂM TRA QUYỀN HỌC VIÊN
    # ======================================================

    if request.user.role != User.Role.STUDENT:

        return HttpResponseForbidden(
            "Bạn không có quyền nộp bài."
        )

    # ======================================================
    # 5.2. LẤY THÔNG TIN BÀI TẬP
    # ======================================================

    bai_tap = get_object_or_404(

        BaiTap.objects.select_related(
            "lop_hoc",
            "lop_hoc__course",
        ),

        pk=bai_tap_id,

        dang_hoat_dong=True,
    )

    lop_hoc = bai_tap.lop_hoc

    # ======================================================
    # 5.3. KIỂM TRA HỌC VIÊN THUỘC LỚP
    # ======================================================

    du_dieu_kien = kiem_tra_dieu_kien_hoc_vien(
        request.user,
        lop_hoc,
    )

    if not du_dieu_kien:

        return HttpResponseForbidden(
            "Bạn chưa đủ điều kiện nộp bài tập này."
        )

    # ======================================================
    # 5.4. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Kiểm tra cả GET và POST.
    # Không cho truy cập trực tiếp bằng URL
    # nếu lớp chưa đủ sĩ số hoặc đã đóng.

    loi_mo_lop = kiem_tra_mo_lop(
        lop_hoc
    )

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 5.5. LẤY BÀI NỘP HIỆN TẠI
    # ======================================================

    bai_nop = BaiNop.objects.filter(
        bai_tap=bai_tap,
        hoc_vien=request.user,
    ).first()

    da_cham = kiem_tra_da_cham(
        bai_nop
    )

    # ======================================================
    # 5.6. XỬ LÝ KHI HỌC VIÊN NỘP BÀI
    # ======================================================

    if request.method == "POST":

        # Không cho nộp lại nếu bài đã được chấm.

        if da_cham:

            messages.error(
                request,
                (
                    "Bài tập đã được chấm. "
                    "Bạn không thể nộp lại."
                ),
            )

            return redirect(
                "bai_tap:nop_bai",
                bai_tap_id=bai_tap.id,
            )

        # ==================================================
        # XỬ LÝ TRONG TRANSACTION
        # ==================================================

        with transaction.atomic():

            # ----------------------------------------------
            # KHÓA KHÓA HỌC
            # ----------------------------------------------

            course_id = lop_hoc.course_id

            Course.objects.select_for_update().get(
                pk=course_id
            )

            # ----------------------------------------------
            # KHÓA VÀ ĐỌC LẠI LỚP HỌC
            # ----------------------------------------------

            lop_hoc = get_object_or_404(

                CourseClass.objects.select_for_update(),

                pk=lop_hoc.pk,

                course_id=course_id,
            )

            # ----------------------------------------------
            # KIỂM TRA LẠI ĐIỀU KIỆN HỌC VIÊN
            # ----------------------------------------------

            if not kiem_tra_dieu_kien_hoc_vien(
                request.user,
                lop_hoc,
            ):

                return HttpResponseForbidden(
                    "Bạn chưa đủ điều kiện nộp bài tập này."
                )

            # ----------------------------------------------
            # KIỂM TRA LẠI ĐIỀU KIỆN MỞ LỚP
            # ----------------------------------------------

            loi_mo_lop = kiem_tra_mo_lop(
                lop_hoc
            )

            if loi_mo_lop:

                return HttpResponseForbidden(
                    loi_mo_lop
                )

            # ----------------------------------------------
            # KHÓA VÀ ĐỌC LẠI BÀI TẬP
            # ----------------------------------------------

            bai_tap = get_object_or_404(

                BaiTap.objects.select_for_update(),

                pk=bai_tap_id,

                lop_hoc=lop_hoc,

                dang_hoat_dong=True,
            )

            # ----------------------------------------------
            # KHÓA VÀ ĐỌC LẠI BÀI NỘP
            # ----------------------------------------------

            bai_nop = (
                BaiNop.objects
                .select_for_update()
                .filter(
                    bai_tap=bai_tap,
                    hoc_vien=request.user,
                )
                .first()
            )

            # ----------------------------------------------
            # KIỂM TRA LẠI TRẠNG THÁI CHẤM ĐIỂM
            # ----------------------------------------------

            da_cham = kiem_tra_da_cham(
                bai_nop
            )

            if da_cham:

                messages.error(
                    request,
                    (
                        "Bài tập đã được chấm. "
                        "Bạn không thể nộp lại."
                    ),
                )

                return redirect(
                    "bai_tap:nop_bai",
                    bai_tap_id=bai_tap.id,
                )

            # ----------------------------------------------
            # LƯU TÊN TỆP BÀI LÀM CŨ
            # ----------------------------------------------

            ten_file_cu = (
                bai_nop.tep_bai_lam.name
                if bai_nop and bai_nop.tep_bai_lam
                else None
            )

            # ----------------------------------------------
            # KHỞI TẠO FORM NỘP BÀI
            # ----------------------------------------------

            form = BaiNopForm(

                request.POST,

                request.FILES,

                instance=bai_nop,
            )

            # ----------------------------------------------
            # KIỂM TRA DỮ LIỆU FORM
            # ----------------------------------------------

            if form.is_valid():

                bai_nop_moi = form.save(
                    commit=False
                )

                bai_nop_moi.bai_tap = bai_tap

                bai_nop_moi.hoc_vien = request.user

                bai_nop_moi.thoi_gian_nop = (
                    timezone.now()
                )

                # ==========================================
                # GIỮ NGUYÊN QUY TẮC NỘP LẠI
                # ==========================================

                # Chỉ bài chưa được chấm mới
                # được phép cập nhật.

                bai_nop_moi.diem = None

                bai_nop_moi.nhan_xet = ""

                bai_nop_moi.nguoi_cham = None

                bai_nop_moi.thoi_gian_cham = None

                # ==========================================
                # KIỂM TRA DỮ LIỆU MODEL
                # ==========================================

                try:

                    bai_nop_moi.full_clean()

                except ValidationError as exc:

                    form.add_error(
                        None,
                        " ".join(exc.messages),
                    )

                else:

                    # ======================================
                    # LƯU BÀI NỘP
                    # ======================================

                    bai_nop_moi.save()

                    # ======================================
                    # LẤY TÊN TỆP MỚI
                    # ======================================

                    ten_file_moi = (
                        bai_nop_moi.tep_bai_lam.name
                        if bai_nop_moi.tep_bai_lam
                        else None
                    )

                    # ======================================
                    # XÓA TỆP CŨ AN TOÀN
                    # ======================================

                    # Chỉ xóa khi tên tệp đã thay đổi.
                    #
                    # Chờ database lưu thành công
                    # rồi mới thực hiện xóa tệp cũ.

                    if (
                        ten_file_cu
                        and ten_file_cu != ten_file_moi
                    ):

                        transaction.on_commit(
                            lambda file_name=ten_file_cu:
                            xoa_file_cu(file_name)
                        )

                    # ======================================
                    # THÔNG BÁO NỘP BÀI THÀNH CÔNG
                    # ======================================

                    messages.success(
                        request,
                        "Nộp bài thành công.",
                    )

                    return redirect(
                        "bai_tap:nop_bai",
                        bai_tap_id=bai_tap.id,
                    )

    # ======================================================
    # 5.7. HIỂN THỊ FORM KHI TRUY CẬP GET
    # ======================================================

    else:

        form = BaiNopForm(
            instance=bai_nop
        )

    # ======================================================
    # 5.8. DỮ LIỆU HIỂN THỊ GIAO DIỆN
    # ======================================================

    context = {

        "bai_tap": bai_tap,

        "bai_nop": bai_nop,

        "form": form,

        "da_cham": da_cham,

        "nop_muon": (
            bai_nop.nop_muon
            if bai_nop
            else False
        ),

    }

    return render(
        request,
        "bai_tap/nop_bai.html",
        context,
    )