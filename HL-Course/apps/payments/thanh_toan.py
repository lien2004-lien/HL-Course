
from urllib.parse import quote, urlencode

from PIL import Image, UnidentifiedImageError

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from .models import Payment
from apps.notifications.admin_alerts import notify_admins


# ==========================================
# CẤU HÌNH BẢO MẬT BIÊN LAI
# ==========================================

MAX_PROOF_SIZE = 5 * 1024 * 1024  # 5 MB

ALLOWED_IMAGE_FORMATS = {
    "JPEG",
    "PNG",
    "WEBP",
}

ALLOWED_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"},
    "PNG": {".png"},
    "WEBP": {".webp"},
}


# ==========================================
# KIỂM TRA ẢNH BIÊN LAI
# ==========================================

def validate_payment_proof(proof):
    """
    Trả về None nếu ảnh hợp lệ.
    Trả về thông báo lỗi nếu ảnh không hợp lệ.
    """

    if proof.size > MAX_PROOF_SIZE:
        return "Ảnh biên lai không được vượt quá 5 MB."

    if proof.size == 0:
        return "Ảnh biên lai không được để trống."

    try:
        from pathlib import Path

        extension = Path(proof.name).suffix.lower()

        # Kiểm tra nội dung ảnh thực tế.
        with Image.open(proof) as image:
            image_format = image.format

            if image_format not in ALLOWED_IMAGE_FORMATS:
                return (
                    "Chỉ chấp nhận ảnh JPEG, PNG hoặc WebP."
                )

            if extension not in ALLOWED_EXTENSIONS[image_format]:
                return (
                    "Phần mở rộng tệp không khớp "
                    "với định dạng ảnh."
                )

            image.verify()

        # Đọc lại ảnh để phát hiện dữ liệu bị hỏng.
        proof.seek(0)

        with Image.open(proof) as image:
            image.load()

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ):
        return "Tệp tải lên không phải ảnh hợp lệ hoặc đã bị hỏng."

    finally:
        proof.seek(0)

    return None


# ==========================================
# TRANG THANH TOÁN
# ==========================================

@login_required
def thanh_toan(request, payment_id):

    # ==========================================
    # 1. LẤY THÔNG TIN THANH TOÁN
    # ==========================================

    payment = get_object_or_404(
        Payment,
        id=payment_id,
        student=request.user,
    )

    # ==========================================
    # 2. THÔNG TIN NGÂN HÀNG
    # ==========================================

    bank_name = "MB Bank"
    bank_account = "0329505455"
    account_name = "NGUYEN HUU LIEN"

    transfer_content = f"HLCOURSE-PAY-{payment.id}"

    # ==========================================
    # 3. XỬ LÝ GỬI BIÊN LAI
    # ==========================================

    if request.method == "POST":

        proof = request.FILES.get("payment_proof")
        confirm = request.POST.get("confirm_transfer")

        # Kiểm tra nhanh trạng thái giao dịch.
        if payment.status == Payment.Status.PAID:
            messages.info(
                request,
                "Giao dịch đã được xác nhận trước đó."
            )
            return redirect(
                "accounts:student_dashboard"
            )

        if payment.status == Payment.Status.CANCELLED:
            messages.error(
                request,
                "Giao dịch đã bị hủy. "
                "Vui lòng đăng ký lại khóa học."
            )
            return redirect(
                "accounts:student_dashboard"
            )

        # ==========================================
        # 4. KIỂM TRA DỮ LIỆU
        # ==========================================

        if not proof:
            messages.error(
                request,
                "Vui lòng tải ảnh biên lai thanh toán."
            )
            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

        if not confirm:
            messages.error(
                request,
                "Bạn cần xác nhận đã chuyển khoản "
                "trước khi gửi."
            )
            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

        validation_error = validate_payment_proof(proof)

        if validation_error:
            messages.error(
                request,
                validation_error,
            )
            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

        # ==========================================
        # 5. KHÓA GIAO DỊCH TRÊN MYSQL
        # ==========================================

        with transaction.atomic():

            # Đọc lại Payment và khóa bản ghi.
            # Admin xác nhận cũng phải sử dụng
            # select_for_update() để đồng bộ.
            locked_payment = get_object_or_404(
                Payment.objects.select_for_update(),
                id=payment_id,
                student=request.user,
            )

            # Kiểm tra lại trạng thái sau khi khóa.
            if locked_payment.status not in (Payment.Status.PENDING, Payment.Status.REJECTED):

                messages.error(
                    request,
                    "Trạng thái giao dịch đã thay đổi. "
                    "Không thể cập nhật biên lai."
                )

                return redirect(
                    "accounts:student_dashboard"
                )

            # Chỉ lưu ảnh biên lai.
            # Không tự động xác nhận thanh toán.
            was_rejected = locked_payment.status == Payment.Status.REJECTED
            locked_payment.payment_proof = proof
            locked_payment.status = Payment.Status.PENDING
            locked_payment.rejection_reason = ""
            locked_payment.rejected_at = None

            locked_payment.save(
                update_fields=[
                    "payment_proof", "status", "rejection_reason", "rejected_at",
                ]
            )

        student_id = request.user.pk
        username = request.user.username
        course_name = payment.course.title
        transaction.on_commit(
            lambda: notify_admins(
                title="Biên lai mới - chờ duyệt thanh toán",
                message=(
                    f"Học viên {username} đã gửi biên lai cho "
                    f"khóa {course_name}, mã thanh toán #{payment_id}. "
                    "Hãy đối soát ngân hàng trước khi duyệt."
                ),
                sender_id=student_id,
            )
        )

        # ==========================================
        # 6. THÔNG BÁO THÀNH CÔNG
        # ==========================================

        messages.success(
            request,
            "Đã nhận biên lai. "
            "Giao dịch đang chờ Admin đối soát; "
            "bạn chưa được cấp quyền học."
        )

        return redirect(
            "accounts:student_dashboard"
        )

    # ==========================================
    # 7. TẠO MÃ VIETQR
    # ==========================================

    qr_query = urlencode(
        {
            "amount": int(payment.amount),
            "addInfo": transfer_content,
            "accountName": account_name,
        },
        quote_via=quote,
    )

    qr_image_url = (
        f"https://img.vietqr.io/image/"
        f"MB-{bank_account}-compact2.png?{qr_query}"
    )

    # ==========================================
    # 8. HIỂN THỊ TRANG THANH TOÁN
    # ==========================================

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
