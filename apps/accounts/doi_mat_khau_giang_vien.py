
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect

from .models import User


@login_required(login_url="accounts:login")
def teacher_change_password(request):

    # Chỉ giảng viên được truy cập
    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền truy cập chức năng này."
        )

    if request.method == "POST":
        form = PasswordChangeForm(
            user=request.user,
            data=request.POST,
        )

        if form.is_valid():
            user = form.save()

            # Giữ trạng thái đăng nhập sau khi đổi mật khẩu
            update_session_auth_hash(request, user)

            messages.success(
                request,
                "Đổi mật khẩu thành công!"
            )

            return redirect("accounts:teacher_profile")

    else:
        form = PasswordChangeForm(
            user=request.user,
        )

    return render(
        request,
        "accounts/giang_vien/doi_mat_khau.html",
        {
            "page_title": "Đổi mật khẩu",
            "active_page": "profile",
            "form": form,
        },
    )
