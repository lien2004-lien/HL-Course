import tempfile
from io import BytesIO

from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class PaymentFlowTests(TestCase):

    def setUp(self):

        self.temp_media = tempfile.TemporaryDirectory()

        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )
        self.media_override.enable()

        self.addCleanup(self.temp_media.cleanup)
        self.addCleanup(self.media_override.disable)

        self.student = User.objects.create_user(
            username="payment_flow_student",
            email="payment_flow_student@example.com",
            password="StrongPass123",
            role="student",
        )

        self.other_student = User.objects.create_user(
            username="payment_flow_other",
            email="payment_flow_other@example.com",
            password="StrongPass123",
            role="student",
        )

        self.teacher = User.objects.create_user(
            username="payment_flow_teacher",
            email="payment_flow_teacher@example.com",
            password="StrongPass123",
            role="teacher",
        )

        self.course = Course.objects.create(
            title="Kiểm thử bảo mật thanh toán",
            description="Kiểm tra tải ảnh biên lai",
            teacher=self.teacher,
            price=500000,
        )

        self.enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        self.payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            enrollment=self.enrollment,
            amount=500000,
            status=Payment.Status.PENDING,
        )

        self.payment_url = reverse(
            "payments:payment_detail",
            args=[self.payment.pk],
        )

    # ==========================================
    # TẠO ẢNH PNG HỢP LỆ
    # ==========================================

    @staticmethod
    def make_proof():

        buffer = BytesIO()

        image = Image.new(
            "RGB",
            (100, 100),
            color="white",
        )

        image.save(
            buffer,
            format="PNG",
        )

        return SimpleUploadedFile(
            "proof.png",
            buffer.getvalue(),
            content_type="image/png",
        )

    # ==========================================
    # 1. BẮT BUỘC ĐĂNG NHẬP
    # ==========================================

    def test_payment_page_requires_login(self):

        response = self.client.get(
            self.payment_url
        )

        self.assertEqual(
            response.status_code,
            302,
        )

    # ==========================================
    # 2. HỌC VIÊN KHÁC KHÔNG ĐƯỢC TRUY CẬP
    # ==========================================

    def test_other_student_cannot_access_payment(self):

        self.client.force_login(
            self.other_student
        )

        response = self.client.get(
            self.payment_url
        )

        self.assertEqual(
            response.status_code,
            404,
        )

    # ==========================================
    # 3. THIẾU BIÊN LAI
    # ==========================================

    def test_missing_proof_is_rejected(self):

        self.client.force_login(
            self.student
        )

        response = self.client.post(
            self.payment_url,
            {
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

        self.assertEqual(
            self.payment.status,
            Payment.Status.PENDING,
        )

    # ==========================================
    # 4. THIẾU XÁC NHẬN CHUYỂN KHOẢN
    # ==========================================

    def test_missing_confirmation_is_rejected(self):

        self.client.force_login(
            self.student
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": self.make_proof(),
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

    # ==========================================
    # 5. TẢI ẢNH KHÔNG ĐƯỢC TỰ ĐỘNG PAID
    # ==========================================

    def test_upload_proof_does_not_mark_payment_paid(self):

        self.client.force_login(
            self.student
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": self.make_proof(),
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()
        self.enrollment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertTrue(
            self.payment.payment_proof
        )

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
    # 6. PAID KHÔNG ĐƯỢC GỬI LẠI
    # ==========================================

    def test_paid_payment_cannot_be_uploaded_again(self):

        self.payment.status = Payment.Status.PAID

        self.payment.save(
            update_fields=["status"]
        )

        self.client.force_login(
            self.student
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": self.make_proof(),
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

        self.assertEqual(
            self.payment.status,
            Payment.Status.PAID,
        )

    # ==========================================
    # 7. CANCELLED KHÔNG ĐƯỢC GỬI BIÊN LAI
    # ==========================================

    def test_cancelled_payment_cannot_accept_proof(self):

        self.payment.status = Payment.Status.CANCELLED

        self.payment.save(
            update_fields=["status"]
        )

        self.client.force_login(
            self.student
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": self.make_proof(),
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

        self.assertEqual(
            self.payment.status,
            Payment.Status.CANCELLED,
        )

    # ==========================================
    # 8. TỪ CHỐI TỆP KHÔNG PHẢI ẢNH
    # ==========================================

    def test_invalid_image_is_rejected(self):

        self.client.force_login(
            self.student
        )

        invalid_file = SimpleUploadedFile(
            "fake.png",
            b"This is not a real image",
            content_type="image/png",
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": invalid_file,
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

    # ==========================================
    # 9. TỪ CHỐI ẢNH VƯỢT QUÁ 5 MB
    # ==========================================

    def test_oversized_image_is_rejected(self):

        self.client.force_login(
            self.student
        )

        oversized_file = SimpleUploadedFile(
            "large.png",
            b"x" * (5 * 1024 * 1024 + 1),
            content_type="image/png",
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": oversized_file,
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

    # ==========================================
    # 10. TỪ CHỐI PHẦN MỞ RỘNG KHÔNG HỢP LỆ
    # ==========================================

    def test_invalid_extension_is_rejected(self):

        self.client.force_login(
            self.student
        )

        valid_image = self.make_proof()

        invalid_extension_file = SimpleUploadedFile(
            "proof.txt",
            valid_image.read(),
            content_type="image/png",
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": invalid_extension_file,
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )

    # ==========================================
    # 11. KHÔNG CHO PHÉP TỆP RỖNG
    # ==========================================

    def test_empty_image_is_rejected(self):

        self.client.force_login(
            self.student
        )

        empty_file = SimpleUploadedFile(
            "empty.png",
            b"",
            content_type="image/png",
        )

        response = self.client.post(
            self.payment_url,
            {
                "payment_proof": empty_file,
                "confirm_transfer": "on",
            },
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertFalse(
            self.payment.payment_proof
        )