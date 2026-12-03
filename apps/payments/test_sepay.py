
import json

from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.notifications.models import Notification

from .models import Payment, SepayTransaction


# ==========================================
# 1. CẤU HÌNH KIỂM THỬ
# ==========================================

TEST_API_KEY = "HLCOURSE_TEST_API_KEY"

TEST_BANK_ACCOUNT = "0000000000"

TEST_BANK_GATEWAY = "MBBank"

TEST_AMOUNT = Decimal("199999")

TEST_TRANSACTION_ID = 900000001


@override_settings(
    SEPAY_WEBHOOK_API_KEY=TEST_API_KEY,
    SEPAY_BANK_ACCOUNT=TEST_BANK_ACCOUNT,
    SEPAY_BANK_GATEWAY=TEST_BANK_GATEWAY,
    EMAIL_BACKEND=(
        "django.core.mail.backends.locmem.EmailBackend"
    ),
    ALLOWED_HOSTS=["testserver", "localhost"],
)
class SepayWebhookTests(TestCase):

    # ======================================
    # 2. TẠO DỮ LIỆU KIỂM THỬ
    # ======================================

    @classmethod
    def setUpTestData(cls):

        cls.teacher = User.objects.create_user(
            username="sepay_test_teacher",
            email="teacher@example.test",
            password="TestPassword123!",
            role=User.Role.TEACHER,
        )

        cls.student = User.objects.create_user(
            username="sepay_test_student",
            email="student@example.test",
            password="TestPassword123!",
            role=User.Role.STUDENT,
        )

        cls.course = Course.objects.create(
            title="Khóa học kiểm thử SePay",
            description="Dữ liệu kiểm thử tự động.",
            price=TEST_AMOUNT,
            teacher=cls.teacher,
            is_active=True,
        )

        cls.enrollment = Enrollment.objects.create(
            student=cls.student,
            course=cls.course,
        )

        cls.payment = Payment.objects.create(
            student=cls.student,
            course=cls.course,
            enrollment=cls.enrollment,
            amount=TEST_AMOUNT,
            status=Payment.Status.PENDING,
        )

        # Tạo thời điểm thanh toán trước 5 phút
        # để tránh sai lệch microsecond khi kiểm thử.

        Payment.objects.filter(
            pk=cls.payment.pk
        ).update(
            created_at=(
                timezone.now()
                - timedelta(minutes=5)
            )
        )

        cls.payment.refresh_from_db()

    # ======================================
    # 3. CHUẨN BỊ TRƯỚC MỖI BÀI TEST
    # ======================================

    def setUp(self):

        self.webhook_url = reverse(
            "payments:sepay_webhook"
        )

        self.status_url = reverse(
            "payments:payment_status",
            args=[self.payment.pk],
        )

        self.authorization = (
            f"Apikey {TEST_API_KEY}"
        )

    # ======================================
    # 4. TẠO JSON GIAO DỊCH GIẢ LẬP
    # ======================================

    def make_payload(self, **overrides):

        transaction_date = timezone.localtime(
            timezone.now(),
            ZoneInfo("Asia/Ho_Chi_Minh"),
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        payload = {
            "id": TEST_TRANSACTION_ID,
            "gateway": TEST_BANK_GATEWAY,
            "transactionDate": transaction_date,
            "accountNumber": TEST_BANK_ACCOUNT,
            "code": None,
            "content": (
                f"HLCOURSE-PAY-{self.payment.pk}"
            ),
            "transferType": "in",
            "transferAmount": int(TEST_AMOUNT),
            "accumulated": int(TEST_AMOUNT),
            "subAccount": None,
            "referenceCode": "SEPAY-TEST-001",
            "description": (
                "Giao dich kiem thu HL-Course"
            ),
        }

        payload.update(overrides)

        return payload

    # ======================================
    # 5. GỬI WEBHOOK GIẢ LẬP
    # ======================================

    def send_webhook(
        self,
        payload,
        authorization=None,
    ):

        if authorization is None:
            authorization = self.authorization

        return self.client.post(
            self.webhook_url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=authorization,
        )

    # ======================================
    # 6. KIỂM TRA CHƯA DUYỆT HỌC PHÍ
    # ======================================

    def assert_payment_pending(self):

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(
            self.payment.sepay_transaction_id
        )

        self.assertIsNone(
            self.payment.paid_at
        )

        self.assertIsNone(
            self.payment.payment_method
        )

        self.assertIsNone(
            self.enrollment.class_group_id
        )

        self.assertFalse(
            CourseClass.objects.filter(
                course=self.course
            ).exists()
        )

        self.assertFalse(
            Notification.objects.filter(
                recipient=self.student
            ).exists()
        )

    # ======================================
    # 7. KIỂM TRA GIAO DỊCH CẦN ĐỐI SOÁT
    # ======================================

    def assert_transaction_review(
        self,
        response,
        transaction_id=TEST_TRANSACTION_ID,
    ):

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTrue(
            response.json()["success"]
        )

        sepay_transaction = (
            SepayTransaction.objects.get(
                transaction_id=transaction_id
            )
        )

        self.assertEqual(
            sepay_transaction.status,
            SepayTransaction.Status.REVIEW,
        )

        self.assertTrue(
            sepay_transaction.processing_note
        )

        self.assertIsNone(
            sepay_transaction.processed_at
        )

        self.assert_payment_pending()

        return sepay_transaction

    # ======================================
    # TEST 01: KHÔNG CÓ API KEY
    # ======================================

    def test_01_missing_api_key(self):

        response = self.client.post(
            self.webhook_url,
            data=json.dumps(
                self.make_payload()
            ),
            content_type="application/json",
        )

        self.assertEqual(
            response.status_code,
            401,
        )

        self.assertFalse(
            SepayTransaction.objects.exists()
        )

        self.assert_payment_pending()

    # ======================================
    # TEST 02: API KEY KHÔNG HỢP LỆ
    # ======================================

    def test_02_invalid_api_key(self):

        response = self.send_webhook(
            self.make_payload(),
            authorization="Apikey INVALID_KEY",
        )

        self.assertEqual(
            response.status_code,
            401,
        )

        self.assertFalse(
            SepayTransaction.objects.exists()
        )

        self.assert_payment_pending()

    # ======================================
    # TEST 03: JSON KHÔNG HỢP LỆ
    # ======================================

    def test_03_invalid_payload(self):

        response = self.send_webhook({})

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertFalse(
            SepayTransaction.objects.exists()
        )

        self.assert_payment_pending()

    # ======================================
    # TEST 04: SAI NỘI DUNG CHUYỂN KHOẢN
    # ======================================

    def test_04_wrong_transfer_content(self):

        payload = self.make_payload(
            content="THANH TOAN HOC PHI"
        )

        response = self.send_webhook(payload)

        sepay_transaction = (
            self.assert_transaction_review(
                response
            )
        )

        self.assertIn(
            "Không tìm thấy mã thanh toán",
            sepay_transaction.processing_note,
        )

    # ======================================
    # TEST 05: MÃ THANH TOÁN KHÔNG TỒN TẠI
    # ======================================

    def test_05_payment_not_found(self):

        missing_payment_id = (
            self.payment.pk + 1000000
        )

        self.assertFalse(
            Payment.objects.filter(
                pk=missing_payment_id
            ).exists()
        )

        payload = self.make_payload(
            content=(
                f"HLCOURSE-PAY-{missing_payment_id}"
            )
        )

        response = self.send_webhook(payload)

        sepay_transaction = (
            self.assert_transaction_review(
                response
            )
        )

        self.assertIn(
            "Không tìm thấy thanh toán",
            sepay_transaction.processing_note,
        )

    # ======================================
    # TEST 06: CHUYỂN THIẾU TIỀN
    # ======================================

    def test_06_underpayment(self):

        payload = self.make_payload(
            transferAmount=int(TEST_AMOUNT) - 1
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 07: CHUYỂN THỪA TIỀN
    # ======================================

    def test_07_overpayment(self):

        payload = self.make_payload(
            transferAmount=int(TEST_AMOUNT) + 1
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 08: SAI TÀI KHOẢN NHẬN TIỀN
    # ======================================

    def test_08_wrong_bank_account(self):

        payload = self.make_payload(
            accountNumber="9999999999"
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 09: SAI NGÂN HÀNG
    # ======================================

    def test_09_wrong_gateway(self):

        payload = self.make_payload(
            gateway="OtherBank"
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 10: GIAO DỊCH TIỀN RA
    # ======================================

    def test_10_outgoing_transfer(self):

        payload = self.make_payload(
            transferType="out"
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 11: GIAO DỊCH PHÁT SINH QUÁ SỚM
    # ======================================

    def test_11_old_transaction(self):

        old_date = timezone.localtime(
            self.payment.created_at
            - timedelta(minutes=10),
            ZoneInfo("Asia/Ho_Chi_Minh"),
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        payload = self.make_payload(
            transactionDate=old_date
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 12: NHIỀU MÃ THANH TOÁN
    # ======================================

    def test_12_multiple_payment_codes(self):

        payment_code = (
            f"HLCOURSE-PAY-{self.payment.pk}"
        )

        payload = self.make_payload(
            content=(
                f"{payment_code} {payment_code}"
            )
        )

        response = self.send_webhook(payload)

        self.assert_transaction_review(response)

    # ======================================
    # TEST 13: THANH TOÁN HỢP LỆ
    # ======================================

    def test_13_valid_payment(self):

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                self.make_payload()
            )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTrue(
            response.json()["success"]
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertEqual(
            self.payment.payment_method,
            Payment.PaymentMethod.SEPAY,
        )

        self.assertIsNotNone(
            self.payment.paid_at
        )

        sepay_transaction = (
            SepayTransaction.objects.get(
                transaction_id=TEST_TRANSACTION_ID
            )
        )

        self.assertEqual(
            sepay_transaction.status,
            SepayTransaction.Status.PROCESSED,
        )

        self.assertEqual(
            self.payment.sepay_transaction_id,
            sepay_transaction.pk,
        )

        self.assertIsNotNone(
            sepay_transaction.processed_at
        )

    # ======================================
    # TEST 14: WEBHOOK GỬI TRÙNG
    # ======================================

    def test_14_duplicate_transaction(self):

        payload = self.make_payload()

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            first_response = self.send_webhook(
                payload
            )

        self.assertEqual(
            first_response.status_code,
            200,
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        original_paid_at = self.payment.paid_at

        original_class_id = (
            self.enrollment.class_group_id
        )

        original_notification_count = (
            Notification.objects.filter(
                recipient=self.student
            ).count()
        )

        self.assertIsNotNone(
            original_class_id
        )

        self.assertEqual(
            original_notification_count,
            1,
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            second_response = self.send_webhook(
                payload
            )

        self.assertEqual(
            second_response.status_code,
            200,
        )

        self.assertTrue(
            second_response.json()["success"]
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            SepayTransaction.objects.count(),
            1,
        )

        self.assertEqual(
            self.payment.paid_at,
            original_paid_at,
        )

        self.assertEqual(
            self.enrollment.class_group_id,
            original_class_id,
        )

        self.assertEqual(
            Notification.objects.filter(
                recipient=self.student
            ).count(),
            original_notification_count,
        )

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

    # ======================================
    # TEST 15: TRÙNG ID NHƯNG KHÁC DỮ LIỆU
    # ======================================

    def test_15_conflicting_transaction(self):

        payload = self.make_payload()

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            first_response = self.send_webhook(
                payload
            )

        self.assertEqual(
            first_response.status_code,
            200,
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        conflicting_payload = payload.copy()

        conflicting_payload["transferAmount"] = (
            int(TEST_AMOUNT) + 1000
        )

        response = self.send_webhook(
            conflicting_payload
        )

        self.assertEqual(
            response.status_code,
            409,
        )

        self.assertFalse(
            response.json()["success"]
        )

        self.assertEqual(
            SepayTransaction.objects.count(),
            1,
        )

        sepay_transaction = (
            SepayTransaction.objects.get(
                transaction_id=TEST_TRANSACTION_ID
            )
        )

        self.assertEqual(
            sepay_transaction.transfer_amount,
            TEST_AMOUNT,
        )

        self.assertEqual(
            sepay_transaction.status,
            SepayTransaction.Status.PROCESSED,
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

    # ======================================
    # TEST 16: PHÂN LỚP THẤT BẠI
    # ======================================

    def test_16_assignment_failure(self):

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            with patch(
                "apps.payments.xu_ly_thanh_toan."
                "assign_enrollment_to_class",
                return_value=None,
            ):

                response = self.send_webhook(
                    self.make_payload()
                )

        self.assertEqual(
            response.status_code,
            503,
        )

        self.assertFalse(
            response.json()["success"]
        )

        self.assert_payment_pending()

        sepay_transaction = (
            SepayTransaction.objects.get(
                transaction_id=TEST_TRANSACTION_ID
            )
        )

        self.assertEqual(
            sepay_transaction.status,
            SepayTransaction.Status.FAILED,
        )

        self.assertIsNone(
            sepay_transaction.processed_at
        )

    # ======================================
    # TEST 17: TỰ ĐỘNG TẠO LỚP MỚI
    # ======================================

    def test_17_automatic_class_creation(self):

        self.assertFalse(
            CourseClass.objects.filter(
                course=self.course
            ).exists()
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                self.make_payload()
            )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertIsNotNone(
            self.enrollment.class_group_id
        )

        class_group = self.enrollment.class_group

        self.assertEqual(
            class_group.course_id,
            self.course.pk,
        )

        self.assertEqual(
            class_group.teacher_id,
            self.teacher.pk,
        )

        self.assertEqual(
            class_group.student_count,
            1,
        )

        self.assertEqual(
            class_group.min_students,
            5,
        )

        self.assertEqual(
            class_group.max_students,
            10,
        )

        self.assertTrue(
            class_group.is_active
        )

        self.assertFalse(
            class_group.is_open
        )

    # ======================================
    # TEST 18: PHÂN VÀO LỚP CÓ SẴN
    # ======================================

    def test_18_assign_existing_class(self):

        existing_class = CourseClass.objects.create(
            name="Lớp kiểm thử có sẵn",
            course=self.course,
            teacher=self.teacher,
            min_students=5,
            max_students=10,
            is_active=True,
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                self.make_payload()
            )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.enrollment.class_group_id,
            existing_class.pk,
        )

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

        self.assertEqual(
            existing_class.student_count,
            1,
        )

    # ======================================
    # TEST 19: TẠO THÔNG BÁO HỌC VIÊN
    # ======================================

    def test_19_payment_notification(self):

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                self.make_payload()
            )

        self.assertEqual(
            response.status_code,
            200,
        )

        notifications = Notification.objects.filter(
            recipient=self.student,
            title="Thanh toán đã được xác nhận",
        )

        self.assertEqual(
            notifications.count(),
            1,
        )

        notification = notifications.get()

        self.enrollment.refresh_from_db()

        self.assertIsNotNone(
            self.enrollment.class_group_id
        )

        self.assertIn(
            self.course.title,
            notification.message,
        )

        self.assertIn(
            self.enrollment.class_group.name,
            notification.message,
        )

    # ======================================
    # TEST 20: API SAU KHI THANH TOÁN
    # ======================================

    def test_20_payment_status_after_success(self):

        self.client.force_login(
            self.student
        )

        before_response = self.client.get(
            self.status_url
        )

        self.assertEqual(
            before_response.status_code,
            200,
        )

        self.assertEqual(
            before_response.json()["status"],
            Payment.Status.PENDING,
        )

        self.assertFalse(
            before_response.json()["is_paid"]
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            webhook_response = self.send_webhook(
                self.make_payload()
            )

        self.assertEqual(
            webhook_response.status_code,
            200,
        )

        after_response = self.client.get(
            self.status_url
        )

        self.assertEqual(
            after_response.status_code,
            200,
        )

        data = after_response.json()

        self.assertTrue(
            data["success"]
        )

        self.assertTrue(
            data["is_paid"]
        )

        self.assertFalse(
            data["is_pending"]
        )

        self.assertEqual(
            data["status"],
            Payment.Status.PAID,
        )

        self.assertEqual(
            data["payment_method"],
            Payment.PaymentMethod.SEPAY,
        )

        self.assertEqual(
            data["redirect_url"],
            reverse(
                "accounts:student_dashboard"
            ),
        )

        self.assertIn(
            "no-store",
            after_response.headers.get(
                "Cache-Control",
                "",
            ),
        )

    # ======================================
    # 8. HỖ TRỢ KIỂM THỬ THỜI GIAN
    # ======================================

    def prepare_payment_time(self):

        # Chọn thời điểm trong quá khứ
        # để giao dịch giả lập không nằm
        # trong tương lai.
        #
        # Cố định microsecond = 527000
        # nhằm tái hiện chính xác lỗi
        # chênh lệch độ chính xác thời gian.

        created_at = (
            timezone.now()
            - timedelta(minutes=5)
        ).replace(
            microsecond=527000
        )

        Payment.objects.filter(
            pk=self.payment.pk
        ).update(
            created_at=created_at
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.created_at,
            created_at,
        )

        self.assertEqual(
            self.payment.created_at.microsecond,
            527000,
        )

        return self.payment.created_at

    def format_sepay_time(
        self,
        transaction_at,
    ):

        return timezone.localtime(
            transaction_at,
            ZoneInfo("Asia/Ho_Chi_Minh"),
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    # ======================================
    # 9. KIỂM TRA THANH TOÁN THÀNH CÔNG
    # ======================================

    def assert_transaction_processed(
        self,
        response,
        transaction_id=TEST_TRANSACTION_ID,
    ):

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTrue(
            response.json()["success"]
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertEqual(
            self.payment.payment_method,
            Payment.PaymentMethod.SEPAY,
        )

        self.assertIsNotNone(
            self.payment.paid_at
        )

        sepay_transaction = (
            SepayTransaction.objects.get(
                transaction_id=transaction_id
            )
        )

        self.assertEqual(
            sepay_transaction.status,
            SepayTransaction.Status.PROCESSED,
        )

        self.assertEqual(
            self.payment.sepay_transaction_id,
            sepay_transaction.pk,
        )

        self.assertIsNotNone(
            sepay_transaction.processed_at
        )

        self.assertEqual(
            SepayTransaction.objects.count(),
            1,
        )

        # Kiểm tra tự động phân lớp.

        self.assertIsNotNone(
            self.enrollment.class_group_id
        )

        class_group = self.enrollment.class_group

        self.assertEqual(
            class_group.course_id,
            self.course.pk,
        )

        self.assertEqual(
            class_group.teacher_id,
            self.teacher.pk,
        )

        self.assertEqual(
            class_group.student_count,
            1,
        )

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

        # Kiểm tra thông báo học viên.

        notifications = Notification.objects.filter(
            recipient=self.student,
            title="Thanh toán đã được xác nhận",
        )

        self.assertEqual(
            notifications.count(),
            1,
        )

        notification = notifications.get()

        self.assertIn(
            self.course.title,
            notification.message,
        )

        self.assertIn(
            class_group.name,
            notification.message,
        )

        return sepay_transaction

    # ======================================
    # TEST 21: GIAO DỊCH PHÁT SINH CÙNG GIÂY
    # ======================================

    def test_21_same_second_transaction(self):

        created_at = self.prepare_payment_time()

        # Ví dụ:
        # Tạo đơn: 10:30:15.527
        # SePay:   10:30:15.000

        transaction_at = created_at.replace(
            microsecond=0
        )

        # Xác nhận dữ liệu thực sự tái hiện
        # trường hợp thời gian SePay nhỏ hơn
        # thời gian tạo đơn ở độ chính xác
        # microsecond.

        self.assertLess(
            transaction_at,
            created_at,
        )

        self.assertEqual(
            transaction_at,
            created_at.replace(
                microsecond=0
            ),
        )

        payload = self.make_payload(
            transactionDate=self.format_sepay_time(
                transaction_at
            )
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                payload
            )

        sepay_transaction = (
            self.assert_transaction_processed(
                response
            )
        )

        # Kiểm tra thời gian gốc không bị
        # thay đổi trong database.

        self.assertEqual(
            self.payment.created_at,
            created_at,
        )

        self.assertEqual(
            sepay_transaction.transaction_at,
            transaction_at,
        )

        self.assertEqual(
            self.payment.created_at.microsecond,
            527000,
        )

        self.assertEqual(
            sepay_transaction.transaction_at.microsecond,
            0,
        )

    # ======================================
    # TEST 22: GIAO DỊCH TRƯỚC MỘT GIÂY
    # ======================================

    def test_22_one_second_before_payment(self):

        created_at = self.prepare_payment_time()

        # Ví dụ:
        # Tạo đơn: 10:30:15.527
        # SePay:   10:30:14.000

        transaction_at = (
            created_at.replace(
                microsecond=0
            )
            - timedelta(seconds=1)
        )

        payload = self.make_payload(
            transactionDate=self.format_sepay_time(
                transaction_at
            )
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                payload
            )

        sepay_transaction = (
            self.assert_transaction_review(
                response
            )
        )

        self.assertIn(
            "Giao dịch phát sinh trước khi",
            sepay_transaction.processing_note,
        )

        self.assertEqual(
            sepay_transaction.transaction_at,
            transaction_at,
        )

        self.assertEqual(
            self.payment.created_at,
            created_at,
        )

        self.assertEqual(
            SepayTransaction.objects.count(),
            1,
        )

    # ======================================
    # TEST 23: GIAO DỊCH SAU MỘT GIÂY
    # ======================================

    def test_23_one_second_after_payment(self):

        created_at = self.prepare_payment_time()

        # Ví dụ:
        # Tạo đơn: 10:30:15.527
        # SePay:   10:30:16.000

        transaction_at = (
            created_at.replace(
                microsecond=0
            )
            + timedelta(seconds=1)
        )

        self.assertGreater(
            transaction_at,
            created_at,
        )

        payload = self.make_payload(
            transactionDate=self.format_sepay_time(
                transaction_at
            )
        )

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.send_webhook(
                payload
            )

        sepay_transaction = (
            self.assert_transaction_processed(
                response
            )
        )

        self.assertEqual(
            sepay_transaction.transaction_at,
            transaction_at,
        )

        self.assertEqual(
            self.payment.created_at,
            created_at,
        )
