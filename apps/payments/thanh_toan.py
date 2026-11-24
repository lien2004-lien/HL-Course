from pathlib import Path
from urllib.parse import quote, urlencode

from PIL import Image, UnidentifiedImageError

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from .models import Payment
from apps.notifications.admin_alerts import notify_admins


# ==========================================
# 1. CẤU HÌNH BẢO MẬT BIÊN LAI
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
# 2. KIỂM TRA ẢNH BIÊN LAI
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
        extension = Path(proof.name).suffix.lower()

        # Kiểm tra định dạng ảnh thực tế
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

        # Đọc lại ảnh để phát hiện dữ liệu bị hỏng
        proof.seek(0)

        with Image.open(proof) as image:
            image.load()

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ):
        return (
            "Tệp tải lên không phải ảnh hợp lệ "
            "hoặc đã bị hỏng."
        )

    finally:
        proof.seek(0)

    return None


# ==========================================
# 3. TRANG THANH TOÁN
# ==========================================

@login_required
def thanh_toan(request, payment_id):

    # ==========================================
    # 3.1. LẤY THÔNG TIN THANH TOÁN
    # ==========================================

    payment = get_object_or_404(
        Payment.objects.select_related("course"),
        id=payment_id,
        student=request.user,
    )

    # ==========================================
    # 3.2. THÔNG TIN NGÂN HÀNG
    # ==========================================

    bank_name = "MB Bank"
    bank_account = "0329505455"
    account_name = "NGUYEN HUU LIEN"

    transfer_content = f"HLCOURSE-PAY-{payment.id}"

    # ==========================================
    # 3.3. XỬ LÝ GỬI BIÊN LAI
    # ==========================================

    if request.method == "POST":

        proof = request.FILES.get("payment_proof")
        confirm = request.POST.get("confirm_transfer")

        # Không cho cập nhật thanh toán đã duyệt
        if payment.status == Payment.Status.PAID:

            messages.info(
                request,
                "Giao dịch đã được Admin duyệt. "
                "Bạn không thể thay đổi biên lai."
            )

            return redirect(
                "accounts:student_dashboard"
            )

        # Không cho cập nhật thanh toán đã hủy
        if payment.status == Payment.Status.CANCELLED:

            messages.error(
                request,
                "Giao dịch đã bị hủy. "
                "Bạn không thể gửi lại biên lai."
            )

            return redirect(
                "accounts:student_dashboard"
            )

        # ==========================================
        # 3.4. KIỂM TRA ẢNH BIÊN LAI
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
                "trước khi gửi biên lai."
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
        # 3.5. KHÓA BẢN GHI TRONG MYSQL
        # ==========================================

        with transaction.atomic():

            locked_payment = get_object_or_404(
                Payment.objects.select_for_update(),
                id=payment_id,
                student=request.user,
            )

            # Cho phép gửi biên lai khi:
            # - PENDING: Chờ duyệt
            # - REJECTED: Đã bị từ chối

            if locked_payment.status not in (
                Payment.Status.PENDING,
                Payment.Status.REJECTED,
            ):

                messages.error(
                    request,
                    "Trạng thái giao dịch đã thay đổi. "
                    "Không thể cập nhật biên lai."
                )

                return redirect(
                    "accounts:student_dashboard"
                )

            # Xác định đây có phải lần gửi lại hay không
            is_resubmission = (
                locked_payment.status
                == Payment.Status.REJECTED
            )

            # ======================================
            # 3.6. CẬP NHẬT BIÊN LAI
            # ======================================

            locked_payment.payment_proof = proof

            # Khi gửi lại biên lai:
            # REJECTED -> PENDING
            locked_payment.status = Payment.Status.PENDING

            # Xóa lý do từ chối cũ
            locked_payment.rejection_reason = ""

            # Xóa thời gian từ chối cũ
            locked_payment.rejected_at = None

            # Lưu trên chính Payment hiện tại
            locked_payment.save(
                update_fields=[
                    "payment_proof",
                    "status",
                    "rejection_reason",
                    "rejected_at",
                ]
            )

            # ======================================
            # 3.7. THÔNG BÁO CHO ADMIN
            # ======================================

            student_id = request.user.pk
            username = request.user.username
            course_name = payment.course.title

            if is_resubmission:

                notification_title = (
                    "Học viên gửi lại biên lai thanh toán"
                )

                notification_message = (
                    f"Học viên {username} đã gửi lại "
                    f"biên lai cho khóa học {course_name}, "
                    f"mã thanh toán #{payment_id}. "
                    "Giao dịch đã chuyển về trạng thái "
                    "chờ duyệt. Vui lòng đối soát ngân hàng."
                )

            else:

                notification_title = (
                    "Biên lai mới - chờ duyệt thanh toán"
                )

                notification_message = (
                    f"Học viên {username} đã gửi biên lai "
                    f"cho khóa học {course_name}, "
                    f"mã thanh toán #{payment_id}. "
                    "Hãy đối soát ngân hàng trước khi duyệt."
                )

            transaction.on_commit(
                lambda: notify_admins(
                    title=notification_title,
                    message=notification_message,
                    sender_id=student_id,
                )
            )

        # ==========================================
        # 3.8. THÔNG BÁO CHO HỌC VIÊN
        # ==========================================

        if is_resubmission:

            messages.success(
                request,
                "Bạn đã gửi lại biên lai thành công. "
                "Giao dịch đã chuyển sang trạng thái "
                "chờ Admin duyệt lại."
            )

        else:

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
    # 4. TẠO MÃ VIETQR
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
    # 5. HIỂN THỊ TRANG THANH TOÁN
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