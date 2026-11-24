from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.shortcuts import redirect, render


# ==========================================================
# 1. CHUYỂN HƯỚNG NGƯỜI DÙNG THEO VAI TRÒ
# ==========================================================

def redirect_by_role(user):
    """
    Chuyển hướng sau khi đăng nhập thành công.

    Admin      -> Trang quản trị Django
    Giảng viên -> Dashboard giảng viên
    Học viên   -> Trang chủ HL-Course
    """

    # ======================================================
    # ADMIN
    # ======================================================

    if user.is_superuser or user.role == "admin":
        return redirect("admin:index")

    # ======================================================
    # GIẢNG VIÊN
    # ======================================================

    if user.role == "teacher":
        return redirect("accounts:teacher_dashboard")

    # ======================================================
    # HỌC VIÊN
    # ======================================================

    # Chuyển về trang chủ chính của website.
    # Không chuyển thẳng vào dashboard học viên.

    return redirect("/")


# ==========================================================
# 2. XỬ LÝ ĐĂNG NHẬP BẰNG GMAIL
# ==========================================================

def login_view(request):

    # ======================================================
    # KIỂM TRA NGƯỜI DÙNG ĐÃ ĐĂNG NHẬP
    # ======================================================

    if request.user.is_authenticated:

        return redirect_by_role(request.user)

    # ======================================================
    # XỬ LÝ KHI NGƯỜI DÙNG GỬI FORM
    # ======================================================

    if request.method == "POST":

        # Lấy Gmail và mật khẩu
        email = request.POST.get(
            "email", ""
        ).strip().lower()

        password = request.POST.get(
            "password", ""
        )

        # ==================================================
        # KIỂM TRA THÔNG TIN ĐẦU VÀO
        # ==================================================

        if not email or not password:

            messages.error(
                request,
                "Vui lòng nhập đầy đủ Gmail và mật khẩu."
            )

        else:

            # ==============================================
            # XÁC THỰC TÀI KHOẢN BẰNG GMAIL
            # ==============================================

            user = authenticate(
                request,
                email=email,
                password=password
            )

            # ==============================================
            # ĐĂNG NHẬP THÀNH CÔNG
            # ==============================================

            if user is not None:

                login(request, user)

                messages.success(
                    request,
                    "Đăng nhập thành công!"
                )

                # ==========================================
                # CHUYỂN HƯỚNG THEO VAI TRÒ
                # ==========================================

                return redirect_by_role(user)

            # ==============================================
            # ĐĂNG NHẬP THẤT BẠI
            # ==============================================

            messages.error(
                request,
                "Gmail hoặc mật khẩu không chính xác."
            )

    # ======================================================
    # HIỂN THỊ TRANG ĐĂNG NHẬP
    # ======================================================

    return render(
        request,
        "accounts/login.html"
    )