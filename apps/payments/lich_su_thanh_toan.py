from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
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

    # Chỉ hiển thị giao dịch đã gửi biên lai
    # hoặc giao dịch đã được xác nhận thanh toán.
    #
    # Không hiển thị giao dịch mới đăng ký
    # nhưng chưa thực hiện thanh toán.

    payments = (
        Payment.objects
        .filter(student=request.user)
        .filter(
            (
                Q(payment_proof__isnull=False)
                & ~Q(payment_proof="")
            )
            | Q(status=Payment.Status.PAID)
        )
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