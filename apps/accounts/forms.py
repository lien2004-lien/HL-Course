from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User


class RegisterForm(UserCreationForm):

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "password1",
            "password2",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].help_text = (
            "Mật khẩu phải có ít nhất 8 ký tự, không giống tên người dùng và không quá phổ biến."
        )
        self.fields["password2"].help_text = (
            "Nhập lại mật khẩu giống như ở trên để xác nhận."
        )

    def clean_role(self):
        role = self.cleaned_data["role"]

        if role == User.Role.ADMIN:
            raise forms.ValidationError(
                "Không được đăng ký tài khoản Admin."
            )

        return role