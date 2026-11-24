from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.enrollments.models import Enrollment

from .models import BaiTap, BaiNop
from .forms import BaiNopForm


@login_required
def nop_bai(request, bai_tap_id):

    # Chỉ học viên mới được nộp bài
    if request.user.role != User.Role.STUDENT:
        return HttpResponseForbidden(
            "Bạn không có quyền nộp bài."
        )

    bai_tap = get_object_or_404(
        BaiTap.objects.select_related(
            "lop_hoc",
            "lop_hoc__course",
        ),
        pk=bai_tap_id,
        dang_hoat_dong=True,
        lop_hoc__is_active=True,
    )

    # Kiểm tra học viên đã được phân vào lớp
    # Khóa miễn phí: không cần thanh toán
    # Khóa có phí: phải thanh toán thành công
    du_dieu_kien = Enrollment.objects.filter(
        student=request.user,
        class_group=bai_tap.lop_hoc,
    ).filter(
        Q(course__price__lte=0)
        | Q(payment__status="paid")
    ).exists()

    if not du_dieu_kien:
        return HttpResponseForbidden(
            "Bạn chưa đủ điều kiện nộp bài tập này."
        )

    bai_nop = BaiNop.objects.filter(
        bai_tap=bai_tap,
        hoc_vien=request.user,
    ).first()

    # Đã chấm điểm hoặc đã ghi nhận thời gian chấm thì khóa nộp lại
    if bai_nop and (
        bai_nop.diem is not None
        or bai_nop.thoi_gian_cham is not None
    ):
        da_cham = True
    else:
        da_cham = False

    if request.method == "POST":

        if da_cham:
            messages.error(
                request,
                "Bài tập đã được chấm. Bạn không thể nộp lại."
            )
            return redirect(
                "bai_tap:nop_bai",
                bai_tap_id=bai_tap.id,
            )

        form = BaiNopForm(
            request.POST,
            request.FILES,
            instance=bai_nop,
        )

        if form.is_valid():

            ten_file_cu = (
                bai_nop.tep_bai_lam.name
                if bai_nop and bai_nop.tep_bai_lam
                else None
            )

            bai_nop_moi = form.save(commit=False)
            bai_nop_moi.bai_tap = bai_tap
            bai_nop_moi.hoc_vien = request.user
            bai_nop_moi.thoi_gian_nop = timezone.now()

            # Chỉ học viên chưa được chấm mới có thể cập nhật
            bai_nop_moi.diem = None
            bai_nop_moi.nhan_xet = ""
            bai_nop_moi.nguoi_cham = None
            bai_nop_moi.thoi_gian_cham = None

            bai_nop_moi.full_clean()
            bai_nop_moi.save()

            # Xóa file cũ sau khi file mới đã lưu thành công
            if ten_file_cu:
                default_storage.delete(ten_file_cu)

            messages.success(
                request,
                "Nộp bài thành công."
            )

            return redirect(
                "bai_tap:nop_bai",
                bai_tap_id=bai_tap.id,
            )

    else:
        form = BaiNopForm(instance=bai_nop)

    context = {
        "bai_tap": bai_tap,
        "bai_nop": bai_nop,
        "form": form,
        "da_cham": da_cham,
        "nop_muon": bai_nop.nop_muon if bai_nop else False,
    }

    return render(
        request,
        "bai_tap/nop_bai.html",
        context,
    )