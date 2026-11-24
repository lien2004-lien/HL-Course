from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.models import Notification

from .models import BaiTap, BaiNop
from .forms import ChamBaiForm


@login_required
def danh_sach_bai_nop(request, bai_tap_id):

    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền xem danh sách bài nộp."
        )

    # Chỉ giảng viên phụ trách lớp mới được xem bài tập
    bai_tap = get_object_or_404(
        BaiTap.objects.select_related("lop_hoc", "lop_hoc__course"),
        pk=bai_tap_id,
        giang_vien=request.user,
        lop_hoc__teacher=request.user,
    )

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
    .order_by("-thoi_gian_nop")
)

    context = {
        "bai_tap": bai_tap,
        "danh_sach_bai_nop": danh_sach_bai_nop,
    }

    return render(
        request,
        "bai_tap/danh_sach_bai_nop.html",
        context,
    )


@login_required
def cham_bai(request, bai_nop_id):

    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền chấm bài."
        )

    bai_nop = get_object_or_404(
        BaiNop.objects.select_related(
            "bai_tap",
            "bai_tap__lop_hoc",
            "hoc_vien",
        ),
        pk=bai_nop_id,
        bai_tap__giang_vien=request.user,
        bai_tap__lop_hoc__teacher=request.user,
    )

    if request.method != "POST":
        return redirect(
            "bai_tap:danh_sach_bai_nop",
            bai_tap_id=bai_nop.bai_tap_id,
        )

    # Không cho chấm lại khi bài đã được chấm
    if (
        bai_nop.diem is not None
        or bai_nop.thoi_gian_cham is not None
    ):
        messages.error(
            request,
            "Bài nộp này đã được chấm."
        )
        return redirect(
            "bai_tap:danh_sach_bai_nop",
            bai_tap_id=bai_nop.bai_tap_id,
        )

    form = ChamBaiForm(request.POST, instance=bai_nop)

    if form.is_valid():

        with transaction.atomic():

            bai_nop = form.save(commit=False)
            bai_nop.nguoi_cham = request.user
            bai_nop.thoi_gian_cham = timezone.now()

            bai_nop.full_clean()
            bai_nop.save()

            # Tạo thông báo cho học viên vừa được chấm bài
            Notification.objects.create(
                recipient=bai_nop.hoc_vien,
                sender=request.user,
                class_group=bai_nop.bai_tap.lop_hoc,
                title="Bài tập đã được chấm điểm",
                message=(
                    f"Bài tập '{bai_nop.bai_tap.tieu_de}' "
                    f"đã được giảng viên chấm. "
                    f"Điểm của bạn: {bai_nop.diem}/10. "
                    f"Vui lòng truy cập mục bài tập để xem nhận xét."
                ),
            )

        messages.success(
            request,
            "Đã lưu điểm, nhận xét và gửi thông báo cho học viên."
        )

    else:
        messages.error(
            request,
            "Dữ liệu chấm bài không hợp lệ. Vui lòng kiểm tra lại."
        )

    return redirect(
        "bai_tap:danh_sach_bai_nop",
        bai_tap_id=bai_nop.bai_tap_id,
    )