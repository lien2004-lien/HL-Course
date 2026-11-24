
import logging

from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin, UserChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import User
from .gui_email_giang_vien import gui_email_tai_khoan_giang_vien


logger = logging.getLogger(__name__)


# =====================================================
# FORM TẠO NGƯỜI DÙNG
# =====================================================

class TaoNguoiDungForm(forms.ModelForm):

    last_name = forms.CharField(
        label="Họ và tên đệm",
        max_length=150,
        required=True,
        help_text="Ví dụ: Nguyễn Hữu",
    )

    first_name = forms.CharField(
        label="Tên",
        max_length=150,
        required=True,
        help_text="Ví dụ: Trung",
    )

    password1 = forms.CharField(
        label="Mật khẩu",
        widget=forms.PasswordInput,
        required=False,
        help_text=(
            "Nếu tạo giảng viên, để trống hai ô mật khẩu. "
            "Hệ thống sẽ gửi email để giảng viên tự đặt mật khẩu."
        ),
    )

    password2 = forms.CharField(
        label="Xác nhận mật khẩu",
        widget=forms.PasswordInput,
        required=False,
    )

    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "last_name",
            "first_name",
            "role",
        )

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Email này đã được sử dụng."
            )

        return email

    def clean(self):
        cleaned_data = super().clean()

        role = cleaned_data.get("role")
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if role == User.Role.TEACHER:
            if password1 or password2:
                raise forms.ValidationError(
                    "Khi tạo giảng viên, hãy để trống hai ô mật khẩu. "
                    "Giảng viên sẽ tự đặt mật khẩu qua email."
                )
        else:
            if not password1:
                self.add_error(
                    "password1",
                    "Vui lòng nhập mật khẩu."
                )

            if not password2:
                self.add_error(
                    "password2",
                    "Vui lòng xác nhận mật khẩu."
                )

            if password1 and password2:
                if password1 != password2:
                    self.add_error(
                        "password2",
                        "Hai mật khẩu không khớp."
                    )
                else:
                    try:
                        validate_password(
                            password1,
                            user=self.instance,
                        )
                    except ValidationError as error:
                        self.add_error("password1", error)

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)

        if user.role == User.Role.TEACHER:
            # Giảng viên tự đặt mật khẩu qua email
            user.set_unusable_password()
        else:
            user.set_password(
                self.cleaned_data["password1"]
            )

        if commit:
            user.save()
            self.save_m2m()

        return user


# =====================================================
# FORM CHỈNH SỬA NGƯỜI DÙNG
# =====================================================

class SuaNguoiDungForm(UserChangeForm):

    last_name = forms.CharField(
        label="Họ và tên đệm",
        max_length=150,
        required=False,
        help_text="Ví dụ: Nguyễn Hữu",
    )

    first_name = forms.CharField(
        label="Tên",
        max_length=150,
        required=False,
        help_text="Ví dụ: Trung",
    )

    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


# =====================================================
# QUẢN TRỊ NGƯỜI DÙNG
# =====================================================

@admin.register(User)
class CustomUserAdmin(UserAdmin):

    add_form = TaoNguoiDungForm
    form = SuaNguoiDungForm

    # DANH SÁCH NGƯỜI DÙNG
    list_display = (
        "email",
        "username",
        "hien_thi_ho_ten",
        "role",
        "is_active",
        "is_staff",
    )

    list_filter = (
        "role",
        "is_active",
        "is_staff",
    )

    search_fields = (
        "email",
        "username",
        "first_name",
        "last_name",
    )

    ordering = ("id",)

    @admin.display(description="Họ và tên")
    def hien_thi_ho_ten(self, obj):
        return obj.get_full_name() or obj.username

    # FORM CHỈNH SỬA
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "username",
                    "password",
                ),
            },
        ),
        (
            "Thông tin cá nhân",
            {
                "fields": (
                    "last_name",
                    "first_name",
                    "email",
                    "avatar",
                ),
            },
        ),
        (
            "Thông tin vai trò",
            {
                "fields": (
                    "role",
                ),
            },
        ),
        (
            "Phân quyền",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (
            "Ngày quan trọng",
            {
                "fields": (
                    "last_login",
                    "date_joined",
                ),
            },
        ),
    )

    # FORM TẠO MỚI
    add_fieldsets = (
        (
            "Thông tin tài khoản",
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "email",
                    "last_name",
                    "first_name",
                    "role",
                    "password1",
                    "password2",
                ),
            },
        ),
    )

    actions = [
        "gui_lai_email_giang_vien",
    ]

    # =================================================
    # GỬI EMAIL KHI TẠO GIẢNG VIÊN
    # =================================================

    def save_model(self, request, obj, form, change):

        la_giang_vien_moi = (
            not change
            and obj.role == User.Role.TEACHER
        )

        super().save_model(request, obj, form, change)

        if not la_giang_vien_moi:
            return

        user_id = obj.pk

        def gui_sau_khi_luu():
            try:
                user = User.objects.get(pk=user_id)

                so_email = gui_email_tai_khoan_giang_vien(
                    user,
                    request,
                )

                if so_email == 1:
                    self.message_user(
                        request,
                        (
                            "Đã gửi email thiết lập mật khẩu "
                            f"đến {user.email}."
                        ),
                        level=messages.SUCCESS,
                    )
                else:
                    self.message_user(
                        request,
                        (
                            "Tài khoản đã được tạo nhưng "
                            "email chưa được gửi."
                        ),
                        level=messages.WARNING,
                    )

            except Exception:
                logger.exception(
                    "Lỗi gửi email mời giảng viên ID=%s",
                    user_id,
                )

                self.message_user(
                    request,
                    (
                        "Đã tạo tài khoản nhưng gửi email thất bại. "
                        "Bạn có thể sử dụng chức năng gửi lại email."
                    ),
                    level=messages.ERROR,
                )

        transaction.on_commit(gui_sau_khi_luu)

    # =================================================
    # GỬI LẠI EMAIL THIẾT LẬP MẬT KHẨU
    # =================================================

    @admin.action(
        description=(
            "Gửi lại email thiết lập mật khẩu "
            "cho giảng viên đã chọn"
        )
    )
    def gui_lai_email_giang_vien(self, request, queryset):

        thanh_cong = 0
        that_bai = 0
        bo_qua = 0

        for user in queryset:

            if (
                user.role != User.Role.TEACHER
                or not user.is_active
                or not user.email
                or user.has_usable_password()
            ):
                bo_qua += 1
                continue

            try:
                so_email = gui_email_tai_khoan_giang_vien(
                    user,
                    request,
                )

                if so_email == 1:
                    thanh_cong += 1
                else:
                    that_bai += 1

            except Exception:
                that_bai += 1

                logger.exception(
                    "Lỗi gửi lại email giảng viên ID=%s",
                    user.pk,
                )

        if thanh_cong:
            self.message_user(
                request,
                f"Đã gửi thành công {thanh_cong} email.",
                level=messages.SUCCESS,
            )

        if bo_qua:
            self.message_user(
                request,
                (
                    f"Đã bỏ qua {bo_qua} tài khoản "
                    "không đủ điều kiện gửi email."
                ),
                level=messages.WARNING,
            )

        if that_bai:
            self.message_user(
                request,
                (
                    f"Có {that_bai} email gửi thất bại. "
                    "Hãy kiểm tra terminal Django."
                ),
                level=messages.ERROR,
            )
