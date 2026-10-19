from urllib.parse import quote, urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.courses.phan_lop import assign_enrollment_to_class

from .models import Payment


@login_required
def thanh_toan(request, payment_id):

    payment = get_object_or_404(
        Payment,
        id=payment_id,
        student=request.user,
    )

    bank_name = "MB Bank"
    bank_account = "0329505455"
    account_name = "NGUYEN HUU LIEN"
    transfer_content = f"HLCOURSE-PAY-{payment.id}"

    if request.method == "POST":
        proof = request.FILES.get("payment_proof")
        confirm = request.POST.get("confirm_transfer")

        if not proof:
            messages.error(request, "Vui lòng chụp ảnh hoặc tải ảnh biên lai thanh toán lên.")
            return redirect("payments:payment_detail", payment_id=payment.id)

        if not confirm:
            messages.error(request, "Bạn cần xác nhận Tôi đã chuyển khoản trước khi gửi.")
            return redirect("payments:payment_detail", payment_id=payment.id)

        if payment.status != Payment.Status.PAID:
            payment.payment_proof = proof
            payment.status = Payment.Status.PAID
            payment.paid_at = timezone.now()
            payment.save(update_fields=["payment_proof", "status", "paid_at"])
            assign_enrollment_to_class(payment.enrollment)

        messages.success(request, "Thanh toán thành công. Chúng tôi đã nhận được xác nhận chuyển khoản.")
        return redirect("accounts:student_dashboard")

    qr_query = urlencode(
        {
            "amount": int(payment.amount),
            "addInfo": transfer_content,
            "accountName": account_name,
        },
        quote_via=quote,
    )
    qr_image_url = f"https://img.vietqr.io/image/MB-{bank_account}-compact2.png?{qr_query}"

    return render(
        request,
        "payments/payment.html",
        {
            "payment": payment,
            "qr_image_url": qr_image_url,
            "bank_name": bank_name,
            "bank_account": bank_account,
            "account_name": account_name,
            "transfer_content": transfer_content,
        },
    )