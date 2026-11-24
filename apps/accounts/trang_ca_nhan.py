
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect

from .models import User


# ============================================
# FORM THAY ĐỔI ẢNH ĐẠI DIỆN
# ============================================

class CapNhatAnhDaiDienForm(forms.ModelForm):

    avatar = forms.ImageField(
        label="Chọn ảnh đại diện",
        required=True,
        widget=forms.ClearableFileInput(
            attrs={
                "class": "avatar-input",
                "accept": "image/jpeg,image/png,image/webp",
            }
        ),
    )

    class Meta:
        model = User
        fields = ("avatar",)

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")

        if not avatar:
            raise forms.ValidationError(
                "Vui lòng chọn ảnh đại diện."
            )

        # Giới hạn dung lượng 5 MB
        if avatar.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "Dung lượng ảnh không được vượt quá 5 MB."
            )

        # Kiểm tra định dạng ảnh
        allowed_formats = ("JPEG", "PNG", "WEBP")

        if getattr(avatar, "image", None):
            image_format = avatar.image.format

            if image_format not in allowed_formats:
                raise forms.ValidationError(
                    "Chỉ chấp nhận ảnh JPG, PNG hoặc WEBP."
                )

        return avatar


# ============================================
# TRANG CÁ NHÂN GIẢNG VIÊN
# ============================================

@login_required(login_url="accounts:login")
def teacher_profile(request):

    # Chỉ cho phép giảng viên truy cập
    if request.user.role != User.Role.TEACHER:
        return HttpResponseForbidden(
            "Bạn không có quyền truy cập trang cá nhân giảng viên."
        )

    user = request.user

    if request.method == "POST":

        form = CapNhatAnhDaiDienForm(
            request.POST,
            request.FILES,
            instance=user,
        )

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Thay đổi ảnh đại diện thành công!"
            )

            return redirect(
                "accounts:teacher_profile"
            )

    else:
        form = CapNhatAnhDaiDienForm()

    context = {
        "page_title": "Thông tin cá nhân",
        "active_page": "profile",
        "profile_user": user,
        "form": form,
    }

    return render(
        request,
        "accounts/giang_vien/trang_ca_nhan.html",
        context,
    )
