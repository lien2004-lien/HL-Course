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


class PaymentProofTests(TestCase):

    def setUp(self):

        # Sử dụng thư mục media tạm thời.
        self.temp_media = tempfile.TemporaryDirectory()

        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )

        self.media_override.enable()

        self.addCleanup(self.temp_media.cleanup)
        self.addCleanup(self.media_override.disable)

    @staticmethod
    def create_valid_proof():

        # Tạo ảnh JPEG hợp lệ bằng Pillow.
        buffer = BytesIO()

        image = Image.new(
            "RGB",
            (100, 100),
            color="white",
        )

        image.save(
            buffer,
            format="JPEG",
        )

        return SimpleUploadedFile(
            "proof.jpg",
            buffer.getvalue(),
            content_type="image/jpeg",
        )

    def test_student_upload_proof_keeps_payment_pending(self):

        # 1. Tạo tài khoản học viên.

        student = User.objects.create_user(
            username="studentpay",
            email="studentpay@example.com",
            password="StrongPass123",
            role="student",
        )

        # 2. Tạo tài khoản giảng viên.

        teacher = User.objects.create_user(
            username="teacherpay",
            email="teacherpay@example.com",
            password="StrongPass123",
            role="teacher",
        )

        # 3. Tạo khóa học.

        course = Course.objects.create(
            title="Khóa học test",
            description="Mô tả khóa học kiểm thử",
            teacher=teacher,
            price=500000,
        )

        # 4. Tạo đăng ký khóa học.

        enrollment = Enrollment.objects.create(
            student=student,
            course=course,
        )

        # 5. Tạo giao dịch chờ thanh toán.

        payment = Payment.objects.create(
            student=student,
            course=course,
            enrollment=enrollment,
            amount=500000,
            status=Payment.Status.PENDING,
        )

        # 6. Đăng nhập bằng tài khoản học viên.

        self.client.force_login(student)

        # 7. Gửi minh chứng thanh toán hợp lệ.

        response = self.client.post(
            reverse(
                "payments:payment_detail",
                args=[payment.id],
            ),
            {
                "payment_proof": self.create_valid_proof(),
                "confirm_transfer": "on",
            },
        )

        # 8. Cập nhật dữ liệu từ database.

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        # 9. Kiểm tra chuyển hướng.

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertRedirects(
            response,
            reverse("accounts:student_dashboard"),
        )

        # 10. Gửi biên lai không được tự động PAID.

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(
            payment.paid_at
        )

        # 11. Chưa được Admin duyệt thì chưa phân lớp.

        self.assertIsNone(
            enrollment.class_group_id
        )

        # 12. Minh chứng đã được lưu.

        self.assertTrue(
            payment.payment_proof
        )

        # 13. Kiểm tra file thực sự tồn tại.

        self.assertTrue(
            payment.payment_proof.storage.exists(
                payment.payment_proof.name
            )
        )

        # 14. Không phát sinh giao dịch trùng.

        self.assertEqual(
            Payment.objects.filter(
                enrollment=enrollment
            ).count(),
            1,
        )