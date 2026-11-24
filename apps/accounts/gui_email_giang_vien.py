
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import User


def gui_email_tai_khoan_giang_vien(user, request):
    """
    Gửi email mời giảng viên thiết lập mật khẩu.
    """

    if user.role != User.Role.TEACHER:
        raise ValueError(
            "Tài khoản không phải giảng viên."
        )

    if not user.is_active:
        raise ValueError(
            "Tài khoản giảng viên chưa được kích hoạt."
        )

    if not user.email:
        raise ValueError(
            "Giảng viên chưa có email."
        )

    if user.has_usable_password():
        raise ValueError(
            "Giảng viên đã có mật khẩu. "
            "Không cần gửi lại email mời."
        )

    uid = urlsafe_base64_encode(
        force_bytes(user.pk)
    )

    token = default_token_generator.make_token(user)

    duong_dan = reverse(
        "accounts:teacher_set_password",
        kwargs={
            "uidb64": uid,
            "token": token,
        },
    )

    link = request.build_absolute_uri(duong_dan)

    ho_ten = user.get_full_name().strip() or user.username

    noi_dung = render_to_string(
        "accounts/email_moi_giang_vien.txt",
        {
            "ho_ten": ho_ten,
            "email": user.email,
            "link_dat_mat_khau": link,
        },
    )

    return send_mail(
        subject="HL-Course - Thiết lập tài khoản giảng viên",
        message=noi_dung,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
