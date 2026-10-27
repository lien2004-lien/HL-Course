
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class PaymentProofTests(TestCase):

    def test_student_upload_proof_keeps_payment_pending(self):
        student = User.objects.create_user(
            username="studentpay",
            password="StrongPass123",
            role="student",
        )

        teacher = User.objects.create_user(
            username="teacherpay",
            password="StrongPass123",
            role="teacher",
        )

        course = Course.objects.create(
            title="Khóa học test",
            description="Mô tả",
            teacher=teacher,
            price=500000,
        )

        enrollment = Enrollment.objects.create(
            student=student,
            course=course,
        )

        payment = Payment.objects.create(
            student=student,
            course=course,
            enrollment=enrollment,
            amount=500000,
            status=Payment.Status.PENDING,
        )

        self.client.force_login(student)

        response = self.client.post(
            reverse(
                "payments:payment_detail",
                args=[payment.id],
            ),
            {
                "payment_proof": SimpleUploadedFile(
                    "proof.jpg",
                    b"fake-image-content",
                    content_type="image/jpeg",
                ),
                "confirm_transfer": "on",
            },
        )

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(response.status_code, 302)

        self.assertRedirects(
            response,
            reverse("accounts:student_dashboard"),
        )

        # Gửi biên lai không được xác nhận PAID.
        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(payment.paid_at)

        # Không được tự động phân lớp.
        self.assertIsNone(enrollment.class_group)

        # Biên lai đã được lưu.
        self.assertTrue(payment.payment_proof)
