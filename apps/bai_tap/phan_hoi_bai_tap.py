from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .models import BaiNop, PhanHoiBaiTap


@login_required
@require_POST
def gui_phan_hoi_bai_tap(request, bai_nop_id):

    bai_nop = get_object_or_404(
        BaiNop.objects.select_related(
            "hoc_vien",
            "bai_tap",
            "bai_tap__lop_hoc",
        ),
        id=bai_nop_id,
    )

    user = request.user

    la_hoc_vien = (
        user.role == "student"
        and bai_nop.hoc_vien_id == user.id
    )

    la_giang_vien = (
        user.role == "teacher"
        and bai_nop.bai_tap.lop_hoc.teacher_id == user.id
    )

    if not (la_hoc_vien or la_giang_vien):
        return HttpResponseForbidden(
            "Bạn không có quyền phản hồi bài nộp này."
        )

    noi_dung = request.POST.get("noi_dung", "").strip()

    if not noi_dung:
        messages.error(
            request,
            "Vui lòng nhập nội dung phản hồi.",
        )

    elif len(noi_dung) > 5000:
        messages.error(
            request,
            "Nội dung phản hồi không được quá 5000 ký tự.",
        )

    else:
        PhanHoiBaiTap.objects.create(
            bai_nop=bai_nop,
            nguoi_gui=user,
            noi_dung=noi_dung,
        )

        messages.success(
            request,
            "Đã gửi phản hồi thành công.",
        )

    if la_hoc_vien:
        return redirect("accounts:student_dashboard")

    return redirect(
        "bai_tap:danh_sach_bai_nop",
        bai_tap_id=bai_nop.bai_tap_id,
    )