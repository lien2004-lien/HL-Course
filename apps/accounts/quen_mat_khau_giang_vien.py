
from django import forms
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm
from django.urls import reverse_lazy

from .models import User


# ==========================================
# FORM QUÊN MẬT KHẨU GIẢNG VIÊN
# ==========================================

class TeacherPasswordResetForm(PasswordResetForm):

    def get_users(self, email):
        """
        Chỉ gửi email đặt lại mật khẩu cho
        giảng viên đang hoạt động và đã có mật khẩu.
        """

        for user in super().get_users(email):
            if user.role == User.Role.TEACHER:
                yield user


# ==========================================
# TRANG NHẬP EMAIL QUÊN MẬT KHẨU
# ==========================================

class TeacherForgotPasswordView(
    auth_views.PasswordResetView
):

    template_name = (
        "accounts/giang_vien/quen_mat_khau.html"
    )

    form_class = TeacherPasswordResetForm

    email_template_name = (
        "accounts/giang_vien/"
        "email_khoi_phuc_mat_khau.txt"
    )

    subject_template_name = (
        "accounts/giang_vien/"
        "tieu_de_khoi_phuc_mat_khau.txt"
    )

    success_url = reverse_lazy(
        "accounts:teacher_forgot_password_done"
    )

    extra_email_context = {
        "site_name": "HL-Course",
    }


# ==========================================
# THÔNG BÁO ĐÃ GỬI EMAIL
# ==========================================

class TeacherForgotPasswordDoneView(
    auth_views.PasswordResetDoneView
):

    template_name = (
        "accounts/giang_vien/"
        "quen_mat_khau_da_gui.html"
    )


# ==========================================
# TRANG ĐẶT MẬT KHẨU MỚI
# ==========================================

class TeacherPasswordResetConfirmView(
    auth_views.PasswordResetConfirmView
):

    template_name = (
        "accounts/giang_vien/"
        "dat_lai_mat_khau.html"
    )

    success_url = reverse_lazy(
        "accounts:teacher_password_reset_complete"
    )


# ==========================================
# TRANG ĐẶT LẠI THÀNH CÔNG
# ==========================================

class TeacherPasswordResetCompleteView(
    auth_views.PasswordResetCompleteView
):

    template_name = (
        "accounts/giang_vien/"
        "dat_lai_mat_khau_thanh_cong.html"
    )
