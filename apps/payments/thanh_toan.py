
from pathlib import Path
from urllib.parse import quote, urlencode

from PIL import Image, UnidentifiedImageError

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.utils import timezone
from django.utils.html import format_html

from .models import Payment
from .ma_thanh_toan import tao_ma_thanh_toan

from apps.notifications.admin_alerts import notify_admins


# ==========================================
# 1. CẤU HÌNH BẢO MẬT BIÊN LAI
# ==========================================

MAX_PROOF_SIZE = 5 * 1024 * 1024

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
# 2. KIỂM TRA THỜI HẠN THANH TOÁN
# ==========================================

def can_make_payment(payment):
    return payment.status in (
        Payment.Status.PENDING,
        Payment.Status.REJECTED,
    )


def get_payment_deadline_message(course):
    return "Vui long lien he Admin."


# ==========================================
# 3. TRANG THÔNG BÁO HẾT HẠN THANH TOÁN
# ==========================================

def render_closed_payment(request, payment):
    return redirect(
        "payments:payment_detail",
        payment_id=payment.id,
    )


def get_payment_csrf_token(request):

    from django.middleware.csrf import get_token

    return get_token(request)


def render_payment_messages(request):

    from django.utils.html import format_html_join

    return format_html_join(
        "",
        '<div class="notice">{}</div>',
        (
            (message,)
            for message in messages.get_messages(request)
        ),
    )


# ==========================================
# 4. KIỂM TRA ẢNH BIÊN LAI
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
# 5. TRANG THANH TOÁN
# ==========================================

@never_cache
@login_required
def thanh_toan(request, payment_id):

    # Lấy thông tin thanh toán.

    payment = get_object_or_404(
        Payment.objects.select_related("course"),
        id=payment_id,
        student=request.user,
    )

    # Thông tin ngân hàng.

    bank_name = "MB Bank"

    bank_account = str(
        getattr(settings, "SEPAY_BANK_ACCOUNT", "")
    ).strip()

    account_name = "NGUYEN HUU LIEN"

    # Mã thanh toán không chứa dấu gạch ngang.

    transfer_content = tao_ma_thanh_toan(payment.id)

    # ======================================
    # XỬ LÝ GỬI BIÊN LAI
    # ======================================

    if request.method == "POST":

        proof = request.FILES.get("payment_proof")

        confirm = request.POST.get("confirm_transfer")

        # Không cho cập nhật thanh toán đã duyệt.

        if payment.status == Payment.Status.PAID:

            messages.info(
                request,
                "Giao dịch đã được xác nhận thanh toán. "
                "Bạn không thể thay đổi biên lai."
            )

            return redirect(
                "accounts:student_dashboard"
            )

        # Không cho cập nhật thanh toán đã hủy.

        if payment.status == Payment.Status.CANCELLED:

            messages.error(
                request,
                "Giao dịch đã bị hủy. "
                "Bạn không thể gửi lại biên lai."
            )

            return redirect(
                "accounts:student_dashboard"
            )

        # Kiểm tra ảnh biên lai.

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

        # Khóa bản ghi thanh toán trong MySQL.

        with transaction.atomic():

            locked_payment = get_object_or_404(
                Payment.objects.select_for_update(),
                id=payment_id,
                student=request.user,
            )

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

            if locked_payment.sepay_transaction_id:

                messages.warning(
                    request,
                    "Giao dịch đã có thông tin ngân hàng. "
                    "Vui lòng liên hệ Admin để đối soát."
                )

                return redirect(
                    "payments:payment_detail",
                    payment_id=payment.id,
                )

            is_resubmission = (
                locked_payment.status
                == Payment.Status.REJECTED
            )

            # Kiểm tra thời hạn tuyển sinh hiện tại.

            is_outside_payment_period = (
                False
            )

            # Cập nhật biên lai.
            # Không tự động xác nhận thanh toán.

            locked_payment.payment_proof = proof

            locked_payment.status = Payment.Status.PENDING

            locked_payment.rejection_reason = ""

            locked_payment.rejected_at = None

            locked_payment.save(
                update_fields=[
                    "payment_proof",
                    "status",
                    "rejection_reason",
                    "rejected_at",
                ]
            )

            # Thông báo cho Admin.

            student_id = request.user.pk

            username = request.user.username

            course_name = locked_payment.course.title

            if is_outside_payment_period:

                notification_title = (
                    "Biên lai ngoài thời hạn tuyển sinh"
                )

                notification_message = (
                    f"Học viên {username} gửi biên lai "
                    f"cho khóa học {course_name}, "
                    f"mã thanh toán #{payment_id}, "
                    "ngoài thời gian tiếp nhận thanh toán. "
                    "Vui lòng kiểm tra thời điểm chuyển tiền "
                    "và trạng thái chốt danh sách. "
                    "Không tự ý tiếp nhận thêm học viên "
                    "vào lớp đã chốt."
                )

            elif is_resubmission:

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

        # Thông báo cho học viên.

        if is_outside_payment_period:

            messages.success(
                request,
                "Đã tiếp nhận biên lai để đối soát. "
                "Khóa học hiện không tiếp nhận thanh toán mới. "
                "Vui lòng chờ Admin kiểm tra giao dịch."
            )

            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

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

    # ======================================
    # KIỂM TRA THỜI HẠN TRƯỚC KHI HIỂN THỊ QR
    # ======================================

    if payment.status in (
        Payment.Status.PENDING,
        Payment.Status.REJECTED,
    ):

        if not can_make_payment(payment):

            return render_closed_payment(
                request,
                payment,
            )

    # ======================================
    # TẠO MÃ VIETQR
    # ======================================

    qr_image_url = ""

    if can_make_payment(payment):

        if bank_account:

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

        else:

            messages.error(
                request,
                "Hệ thống chưa cấu hình tài khoản nhận tiền. "
                "Vui lòng liên hệ Admin."
            )

            return redirect(
                "accounts:student_dashboard"
            )

    # ======================================
    # HIỂN THỊ TRANG THANH TOÁN
    # ======================================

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
            "can_make_payment": can_make_payment(payment),
        },
    )


# ==========================================
# 6. API KIỂM TRA TRẠNG THÁI THANH TOÁN
# ==========================================

@never_cache
@require_GET
def kiem_tra_trang_thai_thanh_toan(request, payment_id):
    """
    API chỉ đọc trạng thái thanh toán từ MySQL.
    Chỉ người sở hữu giao dịch được kiểm tra.
    """

    # Kiểm tra đăng nhập.

    if not request.user.is_authenticated:

        return JsonResponse(
            {
                "success": False,
                "message": (
                    "Phiên đăng nhập đã hết hạn. "
                    "Vui lòng đăng nhập lại."
                ),
            },
            status=401,
        )

    # Kiểm tra quyền sở hữu giao dịch.

    payment = (
        Payment.objects
        .select_related("course")
        .filter(
            id=payment_id,
            student_id=request.user.pk,
        )
        .first()
    )

    if payment is None:

        return JsonResponse(
            {
                "success": False,
                "message": (
                    "Không tìm thấy giao dịch thanh toán."
                ),
            },
            status=404,
        )

    # Xác định trạng thái.

    is_paid = (
        payment.status == Payment.Status.PAID
    )

    is_pending = (
        payment.status == Payment.Status.PENDING
    )

    is_rejected = (
        payment.status == Payment.Status.REJECTED
    )

    is_cancelled = (
        payment.status == Payment.Status.CANCELLED
    )

    has_payment_proof = bool(
        payment.payment_proof
    )

    payment_allowed = can_make_payment(payment)

    payment_period_closed = (
        False
    )

    payment_method = payment.payment_method or ""

    payment_method_display = ""

    paid_at = None

    redirect_url = None

    # ======================================
    # THANH TOÁN THÀNH CÔNG
    # ======================================

    if is_paid:

        message = (
            "Thanh toán thành công. "
            "Học phí của bạn đã được xác nhận."
        )

        if payment_method == Payment.PaymentMethod.SEPAY:

            payment_method_display = (
                "SePay tự động xác nhận"
            )

        elif payment_method == Payment.PaymentMethod.MANUAL:

            payment_method_display = (
                "Admin duyệt thủ công"
            )

        elif payment_method == "reconciled":

            payment_method_display = (
                "Admin đối soát SePay"
            )

        else:

            payment_method_display = (
                "Đã xác nhận thanh toán"
            )

        if payment.paid_at:

            paid_at = timezone.localtime(
                payment.paid_at
            ).strftime("%d/%m/%Y %H:%M:%S")

        redirect_url = reverse(
            "accounts:student_dashboard"
        )

    # ======================================
    # GIAO DỊCH NGOÀI THỜI HẠN
    # ======================================

    elif (
        payment_period_closed
        and (is_pending or is_rejected)
    ):

        message = get_payment_deadline_message(
            payment.course
        )

        if has_payment_proof:

            message += (
                " Hệ thống đã nhận biên lai. "
                "Vui lòng chờ Admin đối soát."
            )

        else:

            message += (
                " Nếu đã chuyển tiền, "
                "vui lòng liên hệ Admin hoặc gửi biên lai "
                "để được đối soát."
            )

    # ======================================
    # ĐANG CHỜ THANH TOÁN
    # ======================================

    elif is_pending:

        if has_payment_proof:

            message = (
                "Biên lai đã được gửi. "
                "Giao dịch đang chờ xác nhận."
            )

        else:

            message = (
                "Hệ thống chưa ghi nhận "
                "thanh toán thành công."
            )

    # ======================================
    # THANH TOÁN BỊ TỪ CHỐI
    # ======================================

    elif is_rejected:

        message = (
            "Thanh toán bị từ chối. "
            "Vui lòng kiểm tra lý do từ chối "
            "và liên hệ Admin để đối soát."
        )

    # ======================================
    # THANH TOÁN ĐÃ HỦY
    # ======================================

    elif is_cancelled:

        message = (
            "Giao dịch đã bị hủy. "
            "Không thực hiện chuyển khoản "
            "cho giao dịch này."
        )

    else:

        message = (
            "Không thể xác định trạng thái giao dịch. "
            "Vui lòng liên hệ Admin."
        )

    # ======================================
    # TRẢ VỀ DỮ LIỆU JSON
    # ======================================

    return JsonResponse(
        {
            "success": True,

            "payment_id": payment.pk,

            "status": payment.status,

            "status_display": payment.get_status_display(),

            "is_paid": is_paid,

            "is_pending": is_pending,

            "is_rejected": is_rejected,

            "is_cancelled": is_cancelled,

            "has_payment_proof": has_payment_proof,

            "payment_method": payment_method,

            "payment_method_display": payment_method_display,

            "paid_at": paid_at,

            "can_make_payment": payment_allowed,

            "payment_period_closed": payment_period_closed,

            "is_enrollment_finalized": (
                False
            ),

            "registration_end_date": (
                None
            ),

            "rejection_reason": (
                payment.rejection_reason
                if is_rejected
                else ""
            ),

            "message": message,

            "redirect_url": redirect_url,

            "checked_at": timezone.localtime(
                timezone.now()
            ).isoformat(),
        },
        json_dumps_params={
            "ensure_ascii": False,
        },
    )
