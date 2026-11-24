from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.models import User
from apps.courses.models import CourseClass

from .forms import BaiTapForm


@login_required
def giao_bai_tap(request, lop_hoc_id):

    # Chỉ giảng viên được giao bài
    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền giao bài tập."
        )

    # Lấy lớp và kiểm tra giảng viên phụ trách
    lop_hoc = get_object_or_404(
        CourseClass,
        pk=lop_hoc_id,
        teacher=request.user,
        is_active=True,
    )

    if request.method == "POST":
        form = BaiTapForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():
            bai_tap = form.save(commit=False)

            bai_tap.lop_hoc = lop_hoc
            bai_tap.giang_vien = request.user

            bai_tap.full_clean()
            bai_tap.save()

            messages.success(
                request,
                "Giao bài tập thành công."
            )

            return redirect(
                "bai_tap:giao_bai_tap",
                lop_hoc_id=lop_hoc.id,
            )

    else:
        form = BaiTapForm()

    danh_sach_bai_tap = (
        lop_hoc.danh_sach_bai_tap.all()
    )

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
