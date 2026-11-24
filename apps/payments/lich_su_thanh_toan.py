from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .models import Payment


# ==========================================
# LỊCH SỬ THANH TOÁN CỦA HỌC VIÊN
# ==========================================

@login_required
def payment_history(request):

    # ==========================================
    # 1. KIỂM TRA QUYỀN TRUY CẬP
    # ==========================================

    if request.user.role != "student":

        messages.error(
            request,
            "Chỉ học viên mới được xem lịch sử thanh toán."
        )

        return redirect("courses:course_list")

    # ==========================================
    # 2. LẤY LỊCH SỬ THANH TOÁN
    # ==========================================

    # Chỉ lấy các giao dịch thuộc học viên đăng nhập
    payments = (
        Payment.objects
        .filter(student=request.user)
        .select_related("course")
        .order_by("-created_at", "-id")
    )

    # ==========================================
    # 3. HIỂN THỊ GIAO DIỆN
    # ==========================================

    return render(
        request,
        "payments/lich_su_thanh_toan.html",
        {
            "payments": payments,
        },
    )