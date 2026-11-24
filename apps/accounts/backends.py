
from django.contrib.auth.backends import ModelBackend

from .models import User


class EmailBackend(ModelBackend):
    """
    Xác thực người dùng bằng email và mật khẩu.

    Hỗ trợ:
    - Gmail (@gmail.com)
    - Email trường học (@edu.vn)
    - Email công ty
    - Các địa chỉ email hợp lệ khác

    Không cho phép đăng nhập bằng username.
    """

    def authenticate(
        self,
        request,
        username=None,
        password=None,
        **kwargs
    ):
        # Nhận email từ form đăng nhập
        email = kwargs.get("email") or username

        if not isinstance(email, str) or not password:
            return None

        # Chuẩn hóa email
        email = email.strip().lower()

        if not email:
            return None

        # Tìm tài khoản theo email, không phân biệt hoa thường
        users = User.objects.filter(
            email__iexact=email
        )

        # Chỉ xác thực khi tìm thấy đúng một tài khoản
        if users.count() != 1:
            return None

        user = users.first()

        # Kiểm tra mật khẩu và trạng thái tài khoản
        if (
            user.check_password(password)
            and self.user_can_authenticate(user)
        ):
            return user

        return None
