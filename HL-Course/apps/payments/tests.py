
from unittest.mock import patch

from django.contrib import admin
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.files.base import ContentFile
from django.test import RequestFactory, TestCase

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment

from .admin import PaymentAdmin
from .models import Payment


class PaymentAdminTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(
            username="admin_payment_test",
            email="admin_test@example.com",
            password="StrongPass123",
        )

        cls.staff = User.objects.create_user(
            username="staff_payment_test",
            password="StrongPass123",
            is_staff=True,
        )

        cls.teacher = User.objects.create_user(
            username="teacher_payment_test",
            password="StrongPass123",
            role="teacher",
        )

        cls.course = Course.objects.create(
            title="Khóa học kiểm thử thanh toán",
            description="Kiểm thử Admin và phân lớp",
            teacher=cls.teacher,
            price=500000,
        )

    def setUp(self):
        self.factory = RequestFactory()
        self.payment_admin = PaymentAdmin(
            Payment,
            admin.site,
        )

    def create_payment(self, number, status=None, has_proof=True):
        student = User.objects.create_user(
            username=f"payment_student_{number}",
            password="StrongPass123",
            role="student",
        )

        enrollment = Enrollment.objects.create(
            student=student,
            course=self.course,
        )

        payment = Payment.objects.create(
            student=student,
            course=self.course,
            enrollment=enrollment,
            amount=500000,
            status=status or Payment.Status.PENDING,
        )

        if has_proof:
            # Chỉ cần giá trị tên file để kiểm tra
            # sự tồn tại của biên lai, không cần ghi
            # file thật lên ổ đĩa.
            payment.payment_proof = f"payments/proofs/test_{number}.jpg"
            payment.save(update_fields=["payment_proof"])

        return payment, enrollment

    def make_request(self, user):
        request = self.factory.post("/admin/payments/payment/")
        request.user = user

        # Cung cấp message storage cho Django Admin.
        request.session = {}
        request._messages = FallbackStorage(request)

        return request

    def confirm(self, user, *payments):
        request = self.make_request(user)

        queryset = Payment.objects.filter(
            pk__in=[payment.pk for payment in payments]
        )

        self.payment_admin.confirm_verified_payments(
            request,
            queryset,
        )

        return request

    def test_superuser_confirms_payment_and_assigns_class(self):
        payment, enrollment = self.create_payment(1)

        self.confirm(self.superuser, payment)

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PAID,
        )
        self.assertIsNotNone(payment.paid_at)
        self.assertIsNotNone(enrollment.class_group_id)

    def test_pending_without_proof_is_skipped(self):
        payment, enrollment = self.create_payment(
            2,
            has_proof=False,
        )

        self.confirm(self.superuser, payment)

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )
        self.assertIsNone(payment.paid_at)
        self.assertIsNone(enrollment.class_group_id)

    def test_paid_payment_is_not_processed_again(self):
        payment, enrollment = self.create_payment(3)

        self.confirm(self.superuser, payment)

        payment.refresh_from_db()
        first_paid_at = payment.paid_at

        first_class_count = CourseClass.objects.filter(
            course=self.course
        ).count()

        self.confirm(self.superuser, payment)

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PAID,
        )
        self.assertEqual(payment.paid_at, first_paid_at)
        self.assertIsNotNone(enrollment.class_group_id)

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            first_class_count,
        )

    def test_non_superuser_cannot_confirm(self):
        payment, enrollment = self.create_payment(4)

        self.confirm(self.staff, payment)

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )
        self.assertIsNone(enrollment.class_group_id)

    def test_assignment_failure_rolls_back_payment(self):
        payment, enrollment = self.create_payment(5)

        with patch(
            "apps.payments.admin.assign_enrollment_to_class",
            side_effect=ValueError("Lỗi phân lớp giả lập"),
        ):
            self.confirm(self.superuser, payment)

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )
        self.assertIsNone(payment.paid_at)
        self.assertIsNone(enrollment.class_group_id)

    def test_one_failed_payment_does_not_block_others(self):
        first_payment, first_enrollment = self.create_payment(6)
        second_payment, second_enrollment = self.create_payment(7)

        from apps.courses.phan_lop import (
            assign_enrollment_to_class as real_assign,
        )

        def assign_with_failure(enrollment):
            if enrollment.pk == first_enrollment.pk:
                raise ValueError("Lỗi giả lập cho học viên đầu tiên")

            return real_assign(enrollment)

        with patch(
            "apps.payments.admin.assign_enrollment_to_class",
            side_effect=assign_with_failure,
        ):
            self.confirm(
                self.superuser,
                first_payment,
                second_payment,
            )

        first_payment.refresh_from_db()
        second_payment.refresh_from_db()
        first_enrollment.refresh_from_db()
        second_enrollment.refresh_from_db()

        self.assertEqual(
            first_payment.status,
            Payment.Status.PENDING,
        )
        self.assertIsNone(first_enrollment.class_group_id)

        self.assertEqual(
            second_payment.status,
            Payment.Status.PAID,
        )
        self.assertIsNotNone(
            second_enrollment.class_group_id
        )

    def test_paid_but_assignment_returns_none_rolls_back(self):
        payment, enrollment = self.create_payment(8)

        with patch(
            "apps.payments.admin.assign_enrollment_to_class",
            return_value=None,
        ):
            self.confirm(self.superuser, payment)

        payment.refresh_from_db()
        enrollment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )
        self.assertIsNone(payment.paid_at)
        self.assertIsNone(enrollment.class_group_id)
