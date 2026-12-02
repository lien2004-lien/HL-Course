from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment
from apps.notifications.models import Notification


class ManualPaymentAdminTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = User.objects.create_superuser(
            username="manual_admin",
            email="admin@example.test",
            password="SafePass123",
        )

        cls.student = User.objects.create_user(
            username="manual_student",
            email="student@example.test",
            password="SafePass123",
            role="student",
        )

        cls.teacher = User.objects.create_user(
            username="manual_teacher",
            email="teacher@example.test",
            password="SafePass123",
            role="teacher",
        )

        cls.course = Course.objects.create(
            title="Khóa học kiểm thử duyệt thanh toán",
            description="Kiểm thử quy trình Admin",
            price=100000,
            teacher=cls.teacher,
        )

        cls.enrollment = Enrollment.objects.create(
            student=cls.student,
            course=cls.course,
        )

        cls.payment = Payment.objects.create(
            student=cls.student,
            course=cls.course,
            enrollment=cls.enrollment,
            amount=100000,
            status=Payment.Status.PENDING,
        )

    def setUp(self):

        self.url = reverse(
            "admin:payments_payment_approve",
            args=[self.payment.pk],
        )

    # Tạo dữ liệu minh chứng giả lập.
    # Không ghi file vào thư mục media thật.

    def add_payment_proof(self):

        self.payment.payment_proof = (
            "payments/proofs/test_receipt.png"
        )

        self.payment.save(
            update_fields=["payment_proof"]
        )

    # Gửi yêu cầu duyệt thanh toán.

    def approve_payment(self):

        return self.client.post(
            self.url,
            {
                "action": "approve",
                "verified_bank": "yes",
            },
        )

    # ==========================================
    # 1. KHÔNG DUYỆT KHI THIẾU MINH CHỨNG
    # ==========================================

    def test_cannot_approve_without_proof(self):

        self.client.force_login(self.admin)

        self.approve_payment()

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(
            self.payment.paid_at
        )

        self.assertIsNone(
            self.enrollment.class_group_id
        )

        self.assertFalse(
            CourseClass.objects.filter(
                course=self.course
            ).exists()
        )

    # ==========================================
    # 2. KHÔNG DUYỆT KHI CHƯA XÁC NHẬN NGÂN HÀNG
    # ==========================================

    def test_cannot_approve_without_bank_verification(self):

        self.add_payment_proof()

        self.client.force_login(self.admin)

        self.client.post(
            self.url,
            {
                "action": "approve",
            },
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(
            self.payment.paid_at
        )

        self.assertIsNone(
            self.enrollment.class_group_id
        )

    # ==========================================
    # 3. DUYỆT THANH TOÁN VÀ PHÂN LỚP MỘT LẦN
    # ==========================================

    def test_approve_once_assigns_class(self):

        self.add_payment_proof()

        self.client.force_login(self.admin)

        response = self.approve_payment()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertIsNotNone(
            self.payment.paid_at
        )

        self.assertIsNotNone(
            self.enrollment.class_group_id
        )

        first_paid_at = self.payment.paid_at

        first_class_id = (
            self.enrollment.class_group_id
        )

        class_group = self.enrollment.class_group

        self.assertEqual(
            class_group.student_count,
            1,
        )

        self.assertEqual(
            class_group.teacher_id,
            self.teacher.pk,
        )

        self.assertTrue(
            class_group.is_waiting
        )

        self.assertFalse(
            class_group.is_open
        )

        # Thử gửi lại yêu cầu duyệt.

        self.approve_payment()

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertEqual(
            self.payment.paid_at,
            first_paid_at,
        )

        self.assertEqual(
            self.enrollment.class_group_id,
            first_class_id,
        )

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

        self.assertEqual(
            self.enrollment.class_group.student_count,
            1,
        )

    # ==========================================
    # 4. HỌC VIÊN KHÔNG CÓ QUYỀN DUYỆT
    # ==========================================

    def test_student_cannot_approve(self):

        self.add_payment_proof()

        self.client.force_login(self.student)

        response = self.approve_payment()

        self.assertIn(
            response.status_code,
            (302, 403),
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(
            self.payment.paid_at
        )

        self.assertIsNone(
            self.enrollment.class_group_id
        )

    # ==========================================
    # 5. KHÔNG TỪ CHỐI KHI THIẾU LÝ DO
    # ==========================================

    def test_cannot_reject_without_reason(self):

        self.add_payment_proof()

        self.client.force_login(self.admin)

        self.client.post(
            self.url,
            {
                "action": "reject",
                "rejection_reason": "   ",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

        self.assertFalse(
            self.payment.rejection_reason
        )

        self.assertIsNone(
            self.payment.rejected_at
        )

    # ==========================================
    # 6. TỪ CHỐI THANH TOÁN VỚI LÝ DO HỢP LỆ
    # ==========================================

    def test_reject_payment_with_reason(self):

        self.add_payment_proof()

        self.client.force_login(self.admin)

        reason = (
            "Minh chứng không khớp giao dịch ngân hàng."
        )

        response = self.client.post(
            self.url,
            {
                "action": "reject",
                "rejection_reason": reason,
            },
        )

        self.assertEqual(
            response.status_code,
            302,
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.REJECTED,
        )

        self.assertEqual(
            self.payment.rejection_reason,
            reason,
        )

        self.assertIsNotNone(
            self.payment.rejected_at
        )

        self.assertIsNone(
            self.payment.paid_at
        )

        self.assertIsNone(
            self.enrollment.class_group_id
        )

        self.assertFalse(
            CourseClass.objects.filter(
                course=self.course
            ).exists()
        )

    # ==========================================
    # 7. GỬI THÔNG BÁO SAU KHI DUYỆT
    # ==========================================

    def test_approval_creates_student_notification(self):

        self.add_payment_proof()

        self.client.force_login(self.admin)

        notifications = Notification.objects.filter(
            recipient=self.student,
            title="Thanh toán đã được duyệt",
        )

        before_count = notifications.count()

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            response = self.approve_payment()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertEqual(
            notifications.count(),
            before_count + 1,
        )

        notification = notifications.latest("pk")

        self.assertIn(
            self.course.title,
            notification.message,
        )

        self.assertIn(
            self.enrollment.class_group.name,
            notification.message,
        )

        # Duyệt lại không được gửi thông báo trùng.

        with self.captureOnCommitCallbacks(
            execute=True
        ):

            self.approve_payment()

        self.assertEqual(
            notifications.count(),
            before_count + 1,
        )

    # ==========================================
    # 8. KHÔNG TỪ CHỐI GIAO DỊCH ĐÃ THANH TOÁN
    # ==========================================

    def test_paid_payment_cannot_be_rejected(self):

        self.add_payment_proof()

        self.client.force_login(self.admin)

        response = self.approve_payment()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        first_paid_at = self.payment.paid_at

        first_class_id = (
            self.enrollment.class_group_id
        )

        self.client.post(
            self.url,
            {
                "action": "reject",
                "rejection_reason": (
                    "Thử từ chối giao dịch đã duyệt."
                ),
            },
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

        self.assertEqual(
            self.payment.paid_at,
            first_paid_at,
        )

        self.assertEqual(
            self.enrollment.class_group_id,
            first_class_id,
        )

        self.assertFalse(
            self.payment.rejection_reason
        )

        self.assertIsNone(
            self.payment.rejected_at
        )

        self.assertEqual(
            self.enrollment.class_group.student_count,
            1,
        )