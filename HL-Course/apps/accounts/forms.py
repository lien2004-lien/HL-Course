import uuid

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        label="Gmail",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Nhập địa chỉ Gmail",
                "autocomplete": "email",
            }
        ),
    )

    first_name = forms.CharField(
        required=True,
        label="Tên",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Nhập tên",
            }
        ),
    )

    last_name = forms.CharField(
        required=True,
        label="Họ",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Nhập họ",
            }
        ),
    )

    class Meta:
        model = User

        fields = [
            "last_name",
            "first_name",
            "email",
            "password1",
            "password2",
        ]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if not email.endswith("@gmail.com"):
            raise forms.ValidationError(
                "Vui lòng sử dụng địa chỉ Gmail."
            )

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Gmail này đã được đăng ký."
            )

        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        # Tạo username nội bộ, không dùng để đăng nhập
        user.username = f"hv_{uuid.uuid4().hex}"

        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]

        # Người đăng ký công khai chỉ có quyền học viên
        user.role = User.Role.STUDENT
        user.is_staff = False
        user.is_superuser = False

        if commit:
            user.save()

        return user