
import json
import logging
import secrets

from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.courses.models import Course

from .models import Payment, SepayTransaction
from .ma_thanh_toan import extract_payment_id
from .xu_ly_thanh_toan import (
    xac_nhan_thanh_toan,
    kiem_tra_thoi_han_thanh_toan,
)


logger = logging.getLogger(__name__)

MAX_BODY_SIZE = 64 * 1024


# ==========================================
# 1. PHẢN HỒI JSON
# ==========================================

def webhook_response(success, message, status=200):

    return JsonResponse(
        {
            "success": success,
            "message": message,
        },
        status=status,
    )


# ==========================================
# 2. KIỂM TRA API KEY
# ==========================================

def verify_sepay_api_key(request):

    expected_key = str(
        getattr(settings, "SEPAY_WEBHOOK_API_KEY", "")
    ).strip()

    if not expected_key:
        return False

    authorization = request.headers.get(
        "Authorization", ""
    )

    expected_authorization = f"Apikey {expected_key}"

    return secrets.compare_digest(
        authorization.encode("utf-8"),
        expected_authorization.encode("utf-8"),
    )


# ==========================================
# 3. KIỂM TRA DỮ LIỆU CHUỖI
# ==========================================

def read_text(
    data,
    field_name,
    max_length,
    required=False,
):

    value = data.get(field_name)

    if value is None:

        if required:
            raise ValueError(
                f"Thiếu trường {field_name}."
            )

        return ""

    if not isinstance(value, str):

        raise ValueError(
            f"Trường {field_name} không hợp lệ."
        )

    value = value.strip()

    if required and not value:

        raise ValueError(
            f"Trường {field_name} không được để trống."
        )

    if len(value) > max_length:

        raise ValueError(
            f"Trường {field_name} vượt quá độ dài."
        )

    return value


# ==========================================
# 4. KIỂM TRA DỮ LIỆU GIAO DỊCH
# ==========================================

def validate_sepay_payload(data):

    if not isinstance(data, dict):

        raise ValueError(
            "Dữ liệu webhook phải là JSON object."
        )

    # ======================================
    # ID GIAO DỊCH SEPAY
    # ======================================

    transaction_id = data.get("id")

    if (
        type(transaction_id) is not int
        or transaction_id <= 0
        or transaction_id > 9223372036854775807
    ):

        raise ValueError(
            "ID giao dịch SePay không hợp lệ."
        )

    # ======================================
    # THÔNG TIN NGÂN HÀNG
    # ======================================

    gateway = read_text(
        data,
        "gateway",
        100,
        required=True,
    )

    account_number = read_text(
        data,
        "accountNumber",
        100,
        required=True,
    )

    # ======================================
    # THỜI GIAN GIAO DỊCH
    # ======================================

    transaction_date = read_text(
        data,
        "transactionDate",
        30,
        required=True,
    )

    try:

        transaction_at = datetime.strptime(
            transaction_date,
            "%Y-%m-%d %H:%M:%S",
        ).replace(
            tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
        )

    except ValueError:

        raise ValueError(
            "Thời gian giao dịch không hợp lệ."
        )

    # ======================================
    # SỐ TIỀN GIAO DỊCH
    # ======================================

    raw_amount = data.get("transferAmount")

    if (
        isinstance(raw_amount, bool)
        or not isinstance(
            raw_amount,
            (int, Decimal, str),
        )
    ):

        raise ValueError(
            "Số tiền giao dịch không hợp lệ."
        )

    try:

        transfer_amount = Decimal(str(raw_amount))

        if not transfer_amount.is_finite():

            raise ValueError(
                "Số tiền giao dịch không hợp lệ."
            )

        if (
            transfer_amount <= 0
            or transfer_amount
            >= Decimal("1000000000000000000")
        ):

            raise ValueError(
                "Số tiền giao dịch vượt giới hạn."
            )

        if transfer_amount != transfer_amount.quantize(
            Decimal("0.01")
        ):

            raise ValueError(
                "Số tiền có quá nhiều chữ số thập phân."
            )

    except InvalidOperation:

        raise ValueError(
            "Số tiền giao dịch không hợp lệ."
        )

    # ======================================
    # CHIỀU GIAO DỊCH
    # ======================================

    transfer_type = read_text(
        data,
        "transferType",
        10,
        required=True,
    )

    if transfer_type not in (
        SepayTransaction.TransferType.IN,
        SepayTransaction.TransferType.OUT,
    ):

        raise ValueError(
            "Chiều giao dịch không hợp lệ."
        )

    # ======================================
    # NỘI DUNG CHUYỂN KHOẢN
    # ======================================

    transfer_content = read_text(
        data,
        "content",
        10000,
    )

    reference_code = read_text(
        data,
        "referenceCode",
        255,
    )

    payment_code = read_text(
        data,
        "code",
        255,
    )

    return {
        "transaction_id": transaction_id,
        "gateway": gateway,
        "account_number": account_number,
        "transaction_at": transaction_at,
        "transfer_amount": transfer_amount,
        "transfer_type": transfer_type,
        "transfer_content": transfer_content,
        "reference_code": reference_code,
        "payment_code": payment_code,
    }


# ==========================================
# 5. ĐÁNH DẤU CẦN ĐỐI SOÁT
# ==========================================

def mark_transaction_for_review(
    sepay_transaction,
    reason,
):

    # Không thay đổi giao dịch đã xử lý thành công.

    if (
        sepay_transaction.status
        == SepayTransaction.Status.PROCESSED
    ):

        return

    sepay_transaction.status = (
        SepayTransaction.Status.REVIEW
    )

    sepay_transaction.processing_note = reason

    sepay_transaction.save(
        update_fields=[
            "status",
            "processing_note",
        ]
    )


# ==========================================
# 6. ĐÁNH DẤU LỖI XỬ LÝ
# ==========================================

def mark_transaction_failed(
    sepay_transaction,
    reason,
):

    # Không ghi đè giao dịch đã xử lý
    # hoặc giao dịch đang cần đối soát.

    if sepay_transaction.status in (
        SepayTransaction.Status.PROCESSED,
        SepayTransaction.Status.REVIEW,
    ):

        return

    sepay_transaction.status = (
        SepayTransaction.Status.FAILED
    )

    sepay_transaction.processing_note = reason

    sepay_transaction.save(
        update_fields=[
            "status",
            "processing_note",
        ]
    )


# ==========================================
# 7. XỬ LÝ GIAO DỊCH SEPAY
# ==========================================

def process_sepay_transaction(transaction_pk):

    with transaction.atomic():

        # ==================================
        # 7.1. KHÓA GIAO DỊCH SEPAY
        # ==================================

        sepay_transaction = (
            SepayTransaction.objects
            .select_for_update()
            .get(pk=transaction_pk)
        )

        # ==================================
        # 7.2. CHỐNG XỬ LÝ TRÙNG
        # ==================================

        if (
            sepay_transaction.status
            == SepayTransaction.Status.PROCESSED
        ):

            return webhook_response(
                True,
                "Giao dịch đã được xử lý.",
            )

        if (
            sepay_transaction.status
            == SepayTransaction.Status.REVIEW
        ):

            return webhook_response(
                True,
                "Giao dịch đang chờ đối soát.",
            )

        # ==================================
        # 7.3. KIỂM TRA CHIỀU GIAO DỊCH
        # ==================================

        if (
            sepay_transaction.transfer_type
            != SepayTransaction.TransferType.IN
        ):

            mark_transaction_for_review(
                sepay_transaction,
                "Đây không phải giao dịch tiền vào.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch tiền ra.",
            )

        # ==================================
        # 7.4. KIỂM TRA CẤU HÌNH NGÂN HÀNG
        # ==================================

        expected_account = str(
            getattr(
                settings,
                "SEPAY_BANK_ACCOUNT",
                "",
            )
        ).strip()

        expected_gateway = str(
            getattr(
                settings,
                "SEPAY_BANK_GATEWAY",
                "",
            )
        ).strip()

        if not expected_account or not expected_gateway:

            mark_transaction_failed(
                sepay_transaction,
                "Chưa cấu hình đầy đủ ngân hàng SePay.",
            )

            return webhook_response(
                False,
                "Chưa cấu hình ngân hàng.",
                status=503,
            )

        # ==================================
        # 7.5. KIỂM TRA TÀI KHOẢN NHẬN TIỀN
        # ==================================

        if (
            sepay_transaction.gateway.casefold()
            != expected_gateway.casefold()
            or sepay_transaction.account_number
            != expected_account
        ):

            mark_transaction_for_review(
                sepay_transaction,
                "Ngân hàng hoặc tài khoản nhận tiền "
                "không khớp cấu hình.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        # ==================================
        # 7.6. NHẬN DIỆN MÃ THANH TOÁN
        # ==================================

        # Hỗ trợ mã cũ HLCOURSE-PAY
        # và mã mới HLCOURSEPAY.

        payment_id = extract_payment_id(
            sepay_transaction.transfer_content
        )

        if payment_id is None:

            mark_transaction_for_review(
                sepay_transaction,
                "Không tìm thấy mã thanh toán "
                "HLCOURSEPAY hoặc HLCOURSE-PAY hợp lệ.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch chưa khớp mã.",
            )

        # ==================================
        # 7.7. TÌM KHÓA HỌC CỦA THANH TOÁN
        # ==================================

        # Chưa khóa Payment tại bước này.
        # Phải khóa Course trước Payment.

        course_id = (
            Payment.objects
            .filter(pk=payment_id)
            .values_list("course_id", flat=True)
            .first()
        )

        if course_id is None:

            mark_transaction_for_review(
                sepay_transaction,
                f"Không tìm thấy thanh toán #{payment_id}.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch chưa khớp đơn.",
            )

        # ==================================
        # 7.8. KHÓA BẢN GHI KHÓA HỌC
        # ==================================

        # Đồng bộ với đăng ký khóa học,
        # xác nhận thanh toán và chốt danh sách.

        course = (
            Course.objects
            .select_for_update()
            .filter(pk=course_id)
            .first()
        )

        if course is None:

            mark_transaction_for_review(
                sepay_transaction,
                "Không tìm thấy khóa học "
                "của đơn thanh toán.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        # ==================================
        # 7.9. KHÓA BẢN GHI THANH TOÁN
        # ==================================

        payment = (
            Payment.objects
            .select_for_update()
            .filter(pk=payment_id)
            .first()
        )

        if payment is None:

            mark_transaction_for_review(
                sepay_transaction,
                f"Không tìm thấy thanh toán #{payment_id}.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch chưa khớp đơn.",
            )

        if payment.course_id != course.pk:

            mark_transaction_for_review(
                sepay_transaction,
                "Thông tin khóa học của đơn thanh toán "
                "đã thay đổi.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        # ==================================
        # 7.10. KIỂM TRA TRẠNG THÁI
        # ==================================

        if payment.status != Payment.Status.PENDING:

            mark_transaction_for_review(
                sepay_transaction,
                f"Thanh toán #{payment_id} "
                f"đang có trạng thái {payment.status}.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        if payment.sepay_transaction_id is not None:

            mark_transaction_for_review(
                sepay_transaction,
                "Đơn thanh toán đã liên kết "
                "với giao dịch SePay khác.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        # ==================================
        # 7.11. KIỂM TRA SỐ TIỀN
        # ==================================

        if (
            sepay_transaction.transfer_amount
            != payment.amount
        ):

            mark_transaction_for_review(
                sepay_transaction,
                f"Số tiền nhận được: "
                f"{sepay_transaction.transfer_amount} VNĐ. "
                f"Học phí cần thanh toán: "
                f"{payment.amount} VNĐ.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch không khớp số tiền.",
            )

        # ==================================
        # 7.12. KIỂM TRA THỜI GIAN GIAO DỊCH
        # ==================================

        # SePay cung cấp thời gian chính xác đến giây.

        payment_created_at = (
            payment.created_at.replace(
                microsecond=0
            )
        )

        if (
            sepay_transaction.transaction_at
            < payment_created_at
        ):

            mark_transaction_for_review(
                sepay_transaction,
                "Giao dịch phát sinh trước khi "
                "tạo yêu cầu thanh toán.",
            )

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        # ==================================
        # 7.13. KIỂM TRA THỜI HẠN TUYỂN SINH
        # ==================================

        allowed, deadline_reason = (
            kiem_tra_thoi_han_thanh_toan(
                course=course,
                sepay_transaction=sepay_transaction,
            )
        )

        if not allowed:

            mark_transaction_for_review(
                sepay_transaction,
                deadline_reason,
            )

            logger.info(
                "Giao dịch SePay %s cần đối soát: %s",
                sepay_transaction.transaction_id,
                deadline_reason,
            )

            # Đã tiếp nhận và lưu giao dịch thành công.
            # Không yêu cầu SePay gửi lại webhook.
            # Không xác nhận học phí.
            # Không phân lớp học viên.

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        # ==================================
        # 7.14. XÁC NHẬN THANH TOÁN
        # ==================================

        confirmed, reason = xac_nhan_thanh_toan(
            payment_id=payment.pk,
            payment_method=(
                Payment.PaymentMethod.SEPAY
            ),
            sepay_transaction_id=sepay_transaction.pk,
        )

        if confirmed:

            return webhook_response(
                True,
                "Xác nhận thanh toán thành công.",
            )

        # ==================================
        # 7.15. ĐỌC LẠI TRẠNG THÁI GIAO DỊCH
        # ==================================

        # Service xác nhận thanh toán có thể đã
        # cập nhật trạng thái thành REVIEW.

        sepay_transaction.refresh_from_db(
            fields=[
                "status",
                "processing_note",
            ]
        )

        if (
            sepay_transaction.status
            == SepayTransaction.Status.REVIEW
        ):

            return webhook_response(
                True,
                "Đã lưu giao dịch cần đối soát.",
            )

        if (
            sepay_transaction.status
            == SepayTransaction.Status.PROCESSED
        ):

            return webhook_response(
                True,
                "Giao dịch đã được xử lý.",
            )

        # ==================================
        # 7.16. LƯU LỖI XỬ LÝ THỰC SỰ
        # ==================================

        mark_transaction_failed(
            sepay_transaction,
            reason,
        )

        logger.warning(
            "Không thể xử lý giao dịch SePay %s: %s",
            sepay_transaction.transaction_id,
            reason,
        )

        return webhook_response(
            False,
            "Chưa thể hoàn tất xác nhận thanh toán.",
            status=503,
        )


# ==========================================
# 8. WEBHOOK TIẾP NHẬN GIAO DỊCH
# ==========================================

@transaction.non_atomic_requests
@csrf_exempt
@require_POST
def sepay_webhook(request):

    # ======================================
    # 8.1. KIỂM TRA CẤU HÌNH API KEY
    # ======================================

    if not str(
        getattr(
            settings,
            "SEPAY_WEBHOOK_API_KEY",
            "",
        )
    ).strip():

        logger.error(
            "Chưa cấu hình SEPAY_WEBHOOK_API_KEY."
        )

        return webhook_response(
            False,
            "Webhook chưa được cấu hình.",
            status=503,
        )

    # ======================================
    # 8.2. XÁC THỰC NGUỒN GỬI
    # ======================================

    if not verify_sepay_api_key(request):

        return webhook_response(
            False,
            "Không có quyền truy cập.",
            status=401,
        )

    # ======================================
    # 8.3. KIỂM TRA KIỂU DỮ LIỆU
    # ======================================

    if request.content_type != "application/json":

        return webhook_response(
            False,
            "Chỉ chấp nhận application/json.",
            status=415,
        )

    # ======================================
    # 8.4. ĐỌC VÀ KIỂM TRA JSON
    # ======================================

    try:

        content_length = request.META.get(
            "CONTENT_LENGTH"
        )

        if (
            content_length
            and int(content_length) > MAX_BODY_SIZE
        ):

            return webhook_response(
                False,
                "Dữ liệu vượt quá kích thước cho phép.",
                status=413,
            )

        raw_body = request.body

        if len(raw_body) > MAX_BODY_SIZE:

            return webhook_response(
                False,
                "Dữ liệu vượt quá kích thước cho phép.",
                status=413,
            )

        data = json.loads(
            raw_body.decode("utf-8"),
            parse_float=Decimal,
        )

        validated_data = validate_sepay_payload(data)

    except (
        ValueError,
        UnicodeDecodeError,
        InvalidOperation,
        RecursionError,
    ):

        return webhook_response(
            False,
            "Dữ liệu giao dịch không hợp lệ.",
            status=400,
        )

    # ======================================
    # 8.5. LƯU GIAO DỊCH VÀO MYSQL
    # ======================================

    try:

        transaction_id = validated_data.pop(
            "transaction_id"
        )

        with transaction.atomic():

            sepay_transaction, created = (
                SepayTransaction.objects.get_or_create(
                    transaction_id=transaction_id,
                    defaults=validated_data,
                )
            )

            if not created:

                # Không ghi đè dữ liệu ngân hàng
                # của giao dịch đã tồn tại.

                for (
                    field_name,
                    field_value,
                ) in validated_data.items():

                    if (
                        getattr(
                            sepay_transaction,
                            field_name,
                        )
                        != field_value
                    ):

                        logger.warning(
                            "Dữ liệu giao dịch SePay %s "
                            "không khớp bản ghi đã lưu.",
                            transaction_id,
                        )

                        return webhook_response(
                            False,
                            "Thông tin giao dịch bị xung đột.",
                            status=409,
                        )

        # ==================================
        # 8.6. XỬ LÝ GIAO DỊCH
        # ==================================

        return process_sepay_transaction(
            sepay_transaction.pk
        )

    except Exception:

        logger.exception(
            "Lỗi tiếp nhận hoặc xử lý webhook SePay."
        )

        return webhook_response(
            False,
            "Máy chủ chưa thể xử lý giao dịch.",
            status=503,
        )
