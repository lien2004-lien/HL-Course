
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import Course
from apps.courses.phan_lop import assign_enrollment_to_class
from apps.notifications.models import Notification

from .models import Payment, SepayTransaction
from .ma_thanh_toan import extract_payment_id


logger = logging.getLogger(__name__)


# ==========================================
# 1. GỬI THÔNG BÁO THANH TOÁN THÀNH CÔNG
# ==========================================

def gui_thong_bao_thanh_toan(
    student_id,
    course_name,
    group_name,
):

    try:

        Notification.objects.create(
            recipient_id=student_id,
            title="Thanh toán đã được xác nhận",
            message=(
                f"Khóa học {course_name} "
                f"đã được xác nhận thanh toán. "
                f"Bạn được phân vào lớp {group_name}."
            ),
        )

    except Exception:

        logger.exception(
            "Không thể gửi thông báo thanh toán "
            "cho học viên %s",
            student_id,
        )


# ==========================================
# 2. KIỂM TRA QUYỀN ADMIN ĐỐI SOÁT
# ==========================================

def co_quyen_doi_soat(admin_user):

    if admin_user is None:
        return False

    if not admin_user.is_authenticated:
        return False

    return (
        admin_user.is_active
        and admin_user.is_staff
        and (
            admin_user.is_superuser
            or getattr(admin_user, "role", None) == "admin"
        )
        and admin_user.has_perm(
            "payments.change_payment"
        )
        and admin_user.has_perm(
            "payments.view_sepaytransaction"
        )
    )


# ==========================================
# 3. KIỂM TRA THỜI HẠN TUYỂN SINH
# ==========================================

def kiem_tra_thoi_han_thanh_toan(
    course,
    sepay_transaction=None,
):
    if not course.is_active:
        return False, "Khoa hoc da ngung hoat dong."

    return True, ""


# ==========================================
# 4. ĐÁNH DẤU GIAO DỊCH CẦN ĐỐI SOÁT
# ==========================================

def danh_dau_can_doi_soat(
    sepay_transaction,
    reason,
):

    if sepay_transaction is None:
        return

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
# 5. XÁC NHẬN THANH TOÁN DÙNG CHUNG
# ==========================================

def xac_nhan_thanh_toan(
    payment_id,
    payment_method=Payment.PaymentMethod.MANUAL,
    sepay_transaction_id=None,
    admin_user=None,
    reconciliation_reason="",
    verified_bank=False,
):
    """
    Xác nhận thanh toán và tự động phân lớp.

    Hỗ trợ:
    - Admin duyệt thủ công bằng biên lai.
    - SePay tự động xác nhận.
    - Admin đối soát giao dịch SePay.

    Kết quả:
    - (True, "") nếu thành công.
    - (False, lý do) nếu thất bại.

    sepay_transaction_id là khóa chính trong MySQL,
    không phải ID giao dịch bên SePay.
    """

    # ======================================
    # 5.1. KIỂM TRA PHƯƠNG THỨC THANH TOÁN
    # ======================================

    if payment_method not in (
        Payment.PaymentMethod.MANUAL,
        Payment.PaymentMethod.SEPAY,
        Payment.PaymentMethod.SEPAY_RECONCILED,
    ):

        return (
            False,
            "Phương thức thanh toán không hợp lệ.",
        )

    is_manual = (
        payment_method == Payment.PaymentMethod.MANUAL
    )

    is_reconciliation = (
        payment_method
        == Payment.PaymentMethod.SEPAY_RECONCILED
    )

    is_sepay = payment_method in (
        Payment.PaymentMethod.SEPAY,
        Payment.PaymentMethod.SEPAY_RECONCILED,
    )

    if is_manual and sepay_transaction_id is not None:

        return (
            False,
            "Thông tin xác nhận thủ công không hợp lệ.",
        )

    if is_sepay and sepay_transaction_id is None:

        return (
            False,
            "Thiếu thông tin giao dịch SePay.",
        )

    # ======================================
    # 5.2. KIỂM TRA YÊU CẦU ĐỐI SOÁT
    # ======================================

    if is_reconciliation:

        if not co_quyen_doi_soat(admin_user):

            return (
                False,
                "Bạn không có quyền đối soát giao dịch SePay.",
            )

        if verified_bank is not True:

            return (
                False,
                "Bạn phải xác nhận đã kiểm tra "
                "và nhận đủ tiền trên tài khoản ngân hàng.",
            )

        if not isinstance(reconciliation_reason, str):

            return (
                False,
                "Lý do đối soát không hợp lệ.",
            )

        reconciliation_reason = (
            reconciliation_reason.strip()
        )

        if not reconciliation_reason:

            return (
                False,
                "Vui lòng nhập lý do đối soát giao dịch.",
            )

        if len(reconciliation_reason) > 2000:

            return (
                False,
                "Lý do đối soát không được vượt quá "
                "2000 ký tự.",
            )

    else:

        if (
            admin_user is not None
            or reconciliation_reason
            or verified_bank
        ):

            return (
                False,
                "Thông tin đối soát không phù hợp "
                "với phương thức thanh toán.",
            )

    try:

        with transaction.atomic():

            # ==================================
            # 5.3. KIỂM TRA LẠI ADMIN
            # ==================================

            reconciliation_admin = None

            if is_reconciliation:

                reconciliation_admin = (
                    User.objects.filter(
                        pk=admin_user.pk
                    ).first()
                )

                if not co_quyen_doi_soat(
                    reconciliation_admin
                ):

                    return (
                        False,
                        "Tài khoản không còn quyền đối soát.",
                    )

            # ==================================
            # 5.4. KHÓA GIAO DỊCH SEPAY
            # ==================================

            sepay_transaction = None

            if is_sepay:

                sepay_transaction = (
                    SepayTransaction.objects
                    .select_for_update()
                    .get(pk=sepay_transaction_id)
                )

            # ==================================
            # 5.5. KHÓA KHÓA HỌC
            # ==================================

            payment_course_id = (
                Payment.objects
                .values_list("course_id", flat=True)
                .get(pk=payment_id)
            )

            course = (
                Course.objects
                .select_for_update()
                .get(pk=payment_course_id)
            )

            # ==================================
            # 5.6. KHÓA BẢN GHI THANH TOÁN
            # ==================================

            payment = (
                Payment.objects
                .select_for_update()
                .get(pk=payment_id)
            )

            if payment.course_id != course.pk:

                return (
                    False,
                    "Thông tin khóa học của giao dịch "
                    "đã thay đổi.",
                )

            # ==================================
            # 5.7. CHỐNG DUYỆT TRÙNG
            # ==================================

            if payment.status == Payment.Status.PAID:

                if (
                    sepay_transaction is not None
                    and payment.sepay_transaction_id
                    == sepay_transaction.pk
                    and sepay_transaction.status
                    == SepayTransaction.Status.PROCESSED
                    and payment.payment_method
                    == payment_method
                ):

                    return True, ""

                return (
                    False,
                    "Giao dịch đã được xác nhận thanh toán.",
                )

            # ==================================
            # 5.8. KIỂM TRA TRẠNG THÁI
            # ==================================

            if payment.status != Payment.Status.PENDING:

                return (
                    False,
                    "Giao dịch không ở trạng thái chờ duyệt.",
                )

            if payment.amount <= 0:

                return (
                    False,
                    "Số tiền thanh toán không hợp lệ.",
                )

            if payment.sepay_transaction_id is not None:

                return (
                    False,
                    "Thanh toán đã liên kết giao dịch SePay.",
                )

            enrollment = payment.enrollment

            if (
                enrollment.student_id != payment.student_id
                or enrollment.course_id != payment.course_id
            ):

                return (
                    False,
                    "Thông tin thanh toán không khớp "
                    "với đăng ký học.",
                )

            # ==================================
            # 5.9. KIỂM TRA DUYỆT THỦ CÔNG
            # ==================================

            if is_manual:

                if not payment.payment_proof:

                    return (
                        False,
                        "Giao dịch chưa có ảnh biên lai.",
                    )

            # ==================================
            # 5.10. KIỂM TRA GIAO DỊCH SEPAY
            # ==================================

            transaction_before_payment = False

            if sepay_transaction is not None:

                if is_reconciliation:

                    if (
                        sepay_transaction.status
                        != SepayTransaction.Status.REVIEW
                    ):

                        return (
                            False,
                            "Giao dịch không ở trạng thái "
                            "cần đối soát.",
                        )

                    if (
                        sepay_transaction.reconciled_by_id
                        is not None
                        or sepay_transaction.reconciled_at
                        is not None
                        or sepay_transaction.reconciliation_reason
                    ):

                        return (
                            False,
                            "Giao dịch đã có thông tin đối soát.",
                        )

                else:

                    if sepay_transaction.status not in (
                        SepayTransaction.Status.RECEIVED,
                        SepayTransaction.Status.FAILED,
                    ):

                        return (
                            False,
                            "Giao dịch SePay không ở trạng thái "
                            "cho phép tự động xác nhận.",
                        )

                # Kiểm tra chiều giao dịch.

                if (
                    sepay_transaction.transfer_type
                    != SepayTransaction.TransferType.IN
                ):

                    return (
                        False,
                        "Đây không phải giao dịch tiền vào.",
                    )

                # Kiểm tra cấu hình ngân hàng.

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

                if not expected_account:

                    return (
                        False,
                        "Chưa cấu hình tài khoản nhận tiền SePay.",
                    )

                if not expected_gateway:

                    return (
                        False,
                        "Chưa cấu hình ngân hàng SePay.",
                    )

                # Kiểm tra tài khoản nhận tiền.

                if (
                    sepay_transaction.account_number.strip()
                    != expected_account
                ):

                    return (
                        False,
                        "Tài khoản nhận tiền không hợp lệ.",
                    )

                # Kiểm tra ngân hàng nhận tiền.

                if (
                    sepay_transaction.gateway.casefold()
                    != expected_gateway.casefold()
                ):

                    return (
                        False,
                        "Ngân hàng nhận tiền không hợp lệ.",
                    )

                # Kiểm tra số tiền.

                if (
                    sepay_transaction.transfer_amount
                    != payment.amount
                ):

                    return (
                        False,
                        "Số tiền chuyển khoản không khớp học phí.",
                    )

                # Kiểm tra mã thanh toán.

                matched_payment_id = extract_payment_id(
                    sepay_transaction.transfer_content
                )

                if matched_payment_id != payment.pk:

                    return (
                        False,
                        "Nội dung chuyển khoản không khớp "
                        "mã thanh toán.",
                    )

                # ==================================
                # 5.11. KIỂM TRA THỜI GIAN GIAO DỊCH
                # ==================================

                payment_created_at = (
                    payment.created_at.replace(
                        microsecond=0
                    )
                )

                transaction_before_payment = (
                    sepay_transaction.transaction_at
                    < payment_created_at
                )

                if (
                    transaction_before_payment
                    and not is_reconciliation
                ):

                    return (
                        False,
                        "Giao dịch phát sinh trước khi "
                        "tạo yêu cầu thanh toán.",
                    )

                # ==================================
                # 5.12. CHỐNG SỬ DỤNG TRÙNG
                # ==================================

                transaction_used = (
                    Payment.objects.filter(
                        sepay_transaction=sepay_transaction,
                    )
                    .exclude(pk=payment.pk)
                    .exists()
                )

                if transaction_used:

                    return (
                        False,
                        "Giao dịch SePay đã được sử dụng.",
                    )

            # ==================================
            # 5.13. KIỂM TRA HẠN TUYỂN SINH
            # ==================================

            allowed, deadline_reason = (
                kiem_tra_thoi_han_thanh_toan(
                    course=course,
                    sepay_transaction=sepay_transaction,
                )
            )

            if not allowed:

                danh_dau_can_doi_soat(
                    sepay_transaction,
                    deadline_reason,
                )

                return False, deadline_reason

            # ==================================
            # 5.14. CẬP NHẬT THANH TOÁN
            # ==================================

            confirmed_at = timezone.now()

            payment.status = Payment.Status.PAID

            payment.paid_at = confirmed_at

            payment.payment_method = payment_method

            payment.rejection_reason = ""

            payment.rejected_at = None

            if sepay_transaction is not None:

                payment.sepay_transaction = (
                    sepay_transaction
                )

            payment.save(
                update_fields=[
                    "status",
                    "paid_at",
                    "payment_method",
                    "rejection_reason",
                    "rejected_at",
                    "sepay_transaction",
                ]
            )

            # ==================================
            # 5.15. TỰ ĐỘNG PHÂN LỚP
            # ==================================

            class_group = assign_enrollment_to_class(
                payment.enrollment
            )

            if class_group is None:

                raise ValueError(
                    "Không thể phân lớp học viên. "
                    "Đã hoàn tác xác nhận thanh toán."
                )

            # ==================================
            # 5.16. CẬP NHẬT GIAO DỊCH SEPAY
            # ==================================

            if sepay_transaction is not None:

                previous_note = (
                    sepay_transaction.processing_note
                )

                sepay_transaction.status = (
                    SepayTransaction.Status.PROCESSED
                )

                sepay_transaction.processed_at = (
                    confirmed_at
                )

                update_fields = [
                    "status",
                    "processing_note",
                    "processed_at",
                ]

                if is_reconciliation:

                    sepay_transaction.reconciled_by = (
                        reconciliation_admin
                    )

                    sepay_transaction.reconciled_at = (
                        confirmed_at
                    )

                    sepay_transaction.reconciliation_reason = (
                        reconciliation_reason
                    )

                    processing_note = (
                        f"Admin {reconciliation_admin.username} "
                        f"đã đối soát thanh toán #{payment.pk} "
                        f"và phân lớp thành công."
                    )

                    if transaction_before_payment:

                        processing_note += (
                            "\nAdmin đã xác nhận ngoại lệ "
                            "thời gian giao dịch."
                        )

                    if previous_note:

                        processing_note += (
                            f"\nGhi chú xử lý trước đối soát: "
                            f"{previous_note}"
                        )

                    sepay_transaction.processing_note = (
                        processing_note
                    )

                    update_fields.extend([
                        "reconciled_by",
                        "reconciled_at",
                        "reconciliation_reason",
                    ])

                else:

                    sepay_transaction.processing_note = (
                        f"Đã xác nhận thanh toán "
                        f"#{payment.pk} và phân lớp thành công."
                    )

                sepay_transaction.save(
                    update_fields=update_fields
                )

            # ==================================
            # 5.17. GỬI THÔNG BÁO HỌC VIÊN
            # ==================================

            student_id = payment.student_id

            course_name = course.title

            group_name = class_group.name

            transaction.on_commit(
                lambda: gui_thong_bao_thanh_toan(
                    student_id=student_id,
                    course_name=course_name,
                    group_name=group_name,
                )
            )

        return True, ""

    # ======================================
    # 5.18. XỬ LÝ NGOẠI LỆ
    # ======================================

    except Payment.DoesNotExist:

        return (
            False,
            "Không tìm thấy yêu cầu thanh toán.",
        )

    except Course.DoesNotExist:

        return (
            False,
            "Không tìm thấy khóa học.",
        )

    except SepayTransaction.DoesNotExist:

        return (
            False,
            "Không tìm thấy giao dịch SePay.",
        )

    except Exception:

        logger.exception(
            "Lỗi xác nhận thanh toán %s",
            payment_id,
        )

        return (
            False,
            "Không thể xác nhận thanh toán hoặc phân lớp. "
            "Vui lòng kiểm tra log máy chủ.",
        )


# ==========================================
# 6. ADMIN ĐỐI SOÁT GIAO DỊCH SEPAY
# ==========================================

def doi_soat_giao_dich_sepay(
    sepay_transaction_id,
    admin_user,
    reconciliation_reason,
    verified_bank=False,
):
    """
    Hàm dành riêng cho chức năng Admin đối soát.

    Tự tìm mã thanh toán từ nội dung giao dịch.
    Không cho Admin tùy ý gán giao dịch ngân hàng
    sang một đơn thanh toán khác.
    """

    if not co_quyen_doi_soat(admin_user):

        return (
            False,
            "Bạn không có quyền đối soát giao dịch SePay.",
        )

    if verified_bank is not True:

        return (
            False,
            "Bạn chưa xác nhận đã nhận đủ tiền.",
        )

    try:

        with transaction.atomic():

            sepay_transaction = (
                SepayTransaction.objects
                .select_for_update()
                .get(pk=sepay_transaction_id)
            )

            payment_id = extract_payment_id(
                sepay_transaction.transfer_content
            )

            if payment_id is None:

                return (
                    False,
                    "Không tìm thấy mã thanh toán hợp lệ "
                    "trong nội dung chuyển khoản.",
                )

            return xac_nhan_thanh_toan(
                payment_id=payment_id,
                payment_method=(
                    Payment.PaymentMethod.SEPAY_RECONCILED
                ),
                sepay_transaction_id=sepay_transaction.pk,
                admin_user=admin_user,
                reconciliation_reason=reconciliation_reason,
                verified_bank=verified_bank,
            )

    except SepayTransaction.DoesNotExist:

        return (
            False,
            "Không tìm thấy giao dịch SePay.",
        )

    except Exception:

        logger.exception(
            "Lỗi đối soát giao dịch SePay %s",
            sepay_transaction_id,
        )

        return (
            False,
            "Không thể đối soát giao dịch SePay. "
            "Vui lòng kiểm tra log máy chủ.",
        )
