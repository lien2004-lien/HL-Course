from django.contrib.auth.backends import ModelBackend

from .models import User


class EmailBackend(ModelBackend):
    """
    Xác thực người dùng bằng email và mật khẩu.
    Không cho phép đăng nhập bằng username.
    """

    def authenticate(
        self,
        request,
        username=None,
        password=None,
        **kwargs
    ):
        email = kwargs.get("email") or username

        if not email or not password:
            return None

        email = email.strip().lower()

        # Chỉ chấp nhận địa chỉ Gmail
        if not email.endswith("@gmail.com"):
            return None

        # Tìm tài khoản theo Gmail
        users = User.objects.filter(email__iexact=email)

        # Không cho đăng nhập nếu Gmail không tồn tại hoặc bị trùng
        if users.count() != 1:
            return None

        user = users.first()

        # Kiểm tra mật khẩu và trạng thái tài khoản
        if user.check_password(password) and self.user_can_authenticate(user):
            return user

        return None