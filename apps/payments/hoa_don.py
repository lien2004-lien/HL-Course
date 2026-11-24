from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .models import Payment


# ==========================================
# XEM PHIẾU XÁC NHẬN THANH TOÁN
# ==========================================

@login_required
def payment_invoice(request, payment_id):

    # ==========================================
    # 1. KIỂM TRA QUYỀN TRUY CẬP
    # ==========================================

    if request.user.role != "student":

        messages.error(
            request,
            "Bạn không có quyền xem phiếu thanh toán."
        )

        return redirect("courses:course_list")

    # ==========================================
    # 2. LẤY THÔNG TIN THANH TOÁN
    # ==========================================

    # Chỉ lấy giao dịch của học viên đang đăng nhập
    payment = get_object_or_404(
        Payment.objects.select_related(
            "course",
            "student"
        ),
        id=payment_id,
        student=request.user,
    )

    # ==========================================
    # 3. KIỂM TRA TRẠNG THÁI THANH TOÁN
    # ==========================================

    # Chỉ cho phép xem phiếu khi Admin đã duyệt
    if payment.status != Payment.Status.PAID:

        messages.warning(
            request,
            "Giao dịch chưa được Admin xác nhận thanh toán. "
            "Bạn chưa thể xem phiếu xác nhận."
        )

        return redirect(
            "payments:payment_history"
        )

    # ==========================================
    # 4. HIỂN THỊ PHIẾU XÁC NHẬN
    # ==========================================

    return render(
        request,
        "payments/hoa_don.html",
        {
            "payment": payment,
        },
    )