from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.notifications.models import Notification

from .models import BaiTap, BaiNop
from .forms import ChamBaiForm


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể xem hoặc chấm bài tập."
        )

    if not lop_hoc.is_open:

        return (
            f"Lớp hiện có "
            f"{lop_hoc.student_count}/"
            f"{lop_hoc.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {lop_hoc.students_needed} "
            f"học viên để đủ điều kiện mở lớp. "
            f"Chưa thể xem hoặc chấm bài tập."
        )

    return None


# ==========================================================
# 2. KIỂM TRA BÀI NỘP ĐÃ ĐƯỢC CHẤM
# ==========================================================

def kiem_tra_da_cham(bai_nop):

    return (
        bai_nop.diem is not None
        or bai_nop.thoi_gian_cham is not None
    )


# ==========================================================
# 3. GIẢNG VIÊN XEM DANH SÁCH BÀI NỘP
# ==========================================================

@login_required
def danh_sach_bai_nop(request, bai_tap_id):

    # ======================================================
    # 3.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != User.Role.TEACHER:

        return HttpResponseForbidden(
            "Bạn không có quyền xem danh sách bài nộp."
        )

    # ======================================================
    # 3.2. LẤY THÔNG TIN BÀI TẬP
    # ======================================================

    # Chỉ giảng viên giao bài và phụ trách lớp
    # mới được phép xem danh sách bài nộp.

    bai_tap = get_object_or_404(

        BaiTap.objects.select_related(
            "lop_hoc",
            "lop_hoc__course",
        ),

        pk=bai_tap_id,

        giang_vien=request.user,

        lop_hoc__teacher=request.user,
    )

    # ======================================================
    # 3.3. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    loi_mo_lop = kiem_tra_mo_lop(
        bai_tap.lop_hoc
    )

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 3.4. LẤY DANH SÁCH BÀI NỘP
    # ======================================================

    danh_sach_bai_nop = (

        BaiNop.objects.filter(
            bai_tap=bai_tap
        )

        .select_related(
            "hoc_vien",
            "nguoi_cham",
        )

        .prefetch_related(
            "cac_phan_hoi__nguoi_gui",
        )

        .order_by(
            "-thoi_gian_nop"
        )

    )

    # ======================================================
    # 3.5. DỮ LIỆU HIỂN THỊ GIAO DIỆN
    # ======================================================

    context = {

        "bai_tap": bai_tap,

        "danh_sach_bai_nop": danh_sach_bai_nop,

    }

    return render(
        request,
        "bai_tap/danh_sach_bai_nop.html",
        context,
    )


# ==========================================================
# 4. GIẢNG VIÊN CHẤM BÀI TẬP
# ==========================================================

@login_required
def cham_bai(request, bai_nop_id):

    # ======================================================
    # 4.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != User.Role.TEACHER:

        return HttpResponseForbidden(
            "Bạn không có quyền chấm bài."
        )

    # ======================================================
    # 4.2. LẤY THÔNG TIN BÀI NỘP
    # ======================================================

    bai_nop = get_object_or_404(

        BaiNop.objects.select_related(
            "bai_tap",
            "bai_tap__lop_hoc",
            "bai_tap__lop_hoc__course",
            "hoc_vien",
        ),

        pk=bai_nop_id,

        bai_tap__giang_vien=request.user,

        bai_tap__lop_hoc__teacher=request.user,
    )

    bai_tap_id = bai_nop.bai_tap_id

    lop_hoc = bai_nop.bai_tap.lop_hoc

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
    # 4.4. CHỈ XỬ LÝ CHẤM BÀI QUA POST
    # ======================================================

    if request.method != "POST":

        return redirect(
            "bai_tap:danh_sach_bai_nop",
            bai_tap_id=bai_tap_id,
        )

    # ======================================================
    # 4.5. KHÔNG CHO PHÉP CHẤM LẠI
    # ======================================================

    if kiem_tra_da_cham(bai_nop):

        messages.error(
            request,
            "Bài nộp này đã được chấm.",
        )

        return redirect(
            "bai_tap:danh_sach_bai_nop",
            bai_tap_id=bai_tap_id,
        )

    # ======================================================
    # 4.6. XỬ LÝ CHẤM BÀI TRONG TRANSACTION
    # ======================================================

    try:

        with transaction.atomic():

            # ==============================================
            # KHÓA KHÓA HỌC
            # ==============================================

            # Thống nhất thứ tự khóa với chức năng
            # phân lớp, giao bài và nộp bài.

            course_id = lop_hoc.course_id

            Course.objects.select_for_update().get(
                pk=course_id
            )

            # ==============================================
            # KHÓA VÀ ĐỌC LẠI LỚP HỌC
            # ==============================================

            lop_hoc = get_object_or_404(

                CourseClass.objects.select_for_update(),

                pk=lop_hoc.pk,

                course_id=course_id,

                teacher=request.user,
            )

            # ==============================================
            # KIỂM TRA LẠI ĐIỀU KIỆN MỞ LỚP
            # ==============================================

            loi_mo_lop = kiem_tra_mo_lop(
                lop_hoc
            )

            if loi_mo_lop:

                return HttpResponseForbidden(
                    loi_mo_lop
                )

            # ==============================================
            # KHÓA VÀ ĐỌC LẠI BÀI TẬP
            # ==============================================

            bai_tap = get_object_or_404(

                BaiTap.objects.select_for_update(),

                pk=bai_tap_id,

                lop_hoc=lop_hoc,

                giang_vien=request.user,
            )

            # ==============================================
            # KHÓA VÀ ĐỌC LẠI BÀI NỘP
            # ==============================================

            bai_nop = get_object_or_404(

                BaiNop.objects.select_for_update(),

                pk=bai_nop_id,

                bai_tap=bai_tap,
            )

            # ==============================================
            # KIỂM TRA LẠI TRẠNG THÁI CHẤM ĐIỂM
            # ==============================================

            # Ngăn việc chấm lại khi có nhiều
            # yêu cầu chấm bài gửi đồng thời.

            if kiem_tra_da_cham(bai_nop):

                messages.error(
                    request,
                    "Bài nộp này đã được chấm.",
                )

                return redirect(
                    "bai_tap:danh_sach_bai_nop",
                    bai_tap_id=bai_tap_id,
                )

            # ==============================================
            # KHỞI TẠO FORM CHẤM BÀI
            # ==============================================

            form = ChamBaiForm(
                request.POST,
                instance=bai_nop,
            )

            # ==============================================
            # KIỂM TRA DỮ LIỆU CHẤM BÀI
            # ==============================================

            if not form.is_valid():

                messages.error(
                    request,
                    (
                        "Dữ liệu chấm bài không hợp lệ. "
                        "Vui lòng kiểm tra lại."
                    ),
                )

                return redirect(
                    "bai_tap:danh_sach_bai_nop",
                    bai_tap_id=bai_tap_id,
                )

            # ==============================================
            # CẬP NHẬT KẾT QUẢ CHẤM BÀI
            # ==============================================

            bai_nop = form.save(
                commit=False
            )

            bai_nop.nguoi_cham = request.user

            bai_nop.thoi_gian_cham = (
                timezone.now()
            )

            # ==============================================
            # KIỂM TRA VÀ LƯU KẾT QUẢ
            # ==============================================

            bai_nop.full_clean()

            bai_nop.save()

            # ==============================================
            # GỬI THÔNG BÁO CHO HỌC VIÊN
            # ==============================================

            Notification.objects.create(

                recipient=bai_nop.hoc_vien,

                sender=request.user,

                class_group=lop_hoc,

                title="Bài tập đã được chấm điểm",

                message=(

                    f"Bài tập '{bai_tap.tieu_de}' "

                    f"đã được giảng viên chấm. "

                    f"Điểm của bạn: {bai_nop.diem}/10. "

                    f"Vui lòng truy cập mục bài tập "
                    f"để xem nhận xét."

                ),
            )

    # ======================================================
    # 4.7. XỬ LÝ LỖI VALIDATION
    # ======================================================

    except ValidationError as exc:

        messages.error(
            request,
            " ".join(exc.messages),
        )

    # ======================================================
    # 4.8. THÔNG BÁO CHẤM BÀI THÀNH CÔNG
    # ======================================================

    else:

        messages.success(
            request,
            (
                "Đã lưu điểm, nhận xét "
                "và gửi thông báo cho học viên."
            ),
        )

    # ======================================================
    # 4.9. QUAY VỀ DANH SÁCH BÀI NỘP
    # ======================================================

    return redirect(
        "bai_tap:danh_sach_bai_nop",
        bai_tap_id=bai_tap_id,
    )