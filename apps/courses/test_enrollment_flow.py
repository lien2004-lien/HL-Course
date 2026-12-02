from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class EnrollmentFlowTests(TestCase):

    def setUp(self):

        self.student = User.objects.create_user(
            username="flow_student",
            email="flow_student@example.com",
            password="StrongPass123",
            role="student",
        )

        self.teacher = User.objects.create_user(
            username="flow_teacher",
            email="flow_teacher@example.com",
            password="StrongPass123",
            role="teacher",
        )

        self.course = Course.objects.create(
            title="Khóa học kiểm thử đăng ký",
            description="Kiểm thử luồng đăng ký và thanh toán",
            price=500000,
            teacher=self.teacher,
            is_active=True,
        )

        self.enroll_url = reverse(
            "courses:enroll_course",
            args=[self.course.pk],
        )

    # 1. Đăng ký lần đầu tạo giao dịch chờ thanh toán.

    def test_first_enrollment_creates_pending_payment(self):

        self.client.force_login(self.student)

        response = self.client.post(self.enroll_url)

        enrollment = Enrollment.objects.get(
            student=self.student,
            course=self.course,
        )

        payment = Payment.objects.get(
            enrollment=enrollment,
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse(
                "payments:payment_detail",
                args=[payment.pk],
            ),
        )

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )

        self.assertEqual(
            payment.amount,
            self.course.price,
        )

        self.assertIsNone(payment.paid_at)
        self.assertIsNone(enrollment.class_group_id)

        self.assertEqual(
            Payment.objects.filter(
                enrollment=enrollment
            ).count(),
            1,
        )

    # 2. Đăng ký lại sử dụng giao dịch đang chờ.

    def test_pending_payment_is_reused(self):

        enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            enrollment=enrollment,
            amount=self.course.price,
            status=Payment.Status.PENDING,
        )

        self.client.force_login(self.student)

        response = self.client.post(self.enroll_url)

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse(
                "payments:payment_detail",
                args=[payment.pk],
            ),
        )

        self.assertEqual(
            Payment.objects.filter(
                enrollment=enrollment
            ).count(),
            1,
        )

        self.assertEqual(
            Enrollment.objects.filter(
                student=self.student,
                course=self.course,
            ).count(),
            1,
        )

        payment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )

    # 3. Đã thanh toán không tạo giao dịch mới.

    def test_paid_payment_is_not_recreated(self):

        enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            enrollment=enrollment,
            amount=self.course.price,
            status=Payment.Status.PAID,
        )

        self.client.force_login(self.student)

        response = self.client.post(self.enroll_url)

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse("accounts:student_dashboard"),
        )

        payment.refresh_from_db()

        self.assertEqual(
            payment.status,
            Payment.Status.PAID,
        )

        self.assertEqual(
            Payment.objects.filter(
                enrollment=enrollment
            ).count(),
            1,
        )

        self.assertEqual(
            Enrollment.objects.filter(
                student=self.student,
                course=self.course,
            ).count(),
            1,
        )

    # 4. Giao dịch đã hủy được kích hoạt lại.

    def test_cancelled_payment_is_reactivated(self):

        enrollment = Enrollment.objects.create(
            student=self.student,
            course=self.course,
        )

        payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            enrollment=enrollment,
            amount=self.course.price,
            status=Payment.Status.CANCELLED,
        )

        self.client.force_login(self.student)

        response = self.client.post(self.enroll_url)

        payment.refresh_from_db()

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse(
                "payments:payment_detail",
                args=[payment.pk],
            ),
        )

        self.assertEqual(
            payment.status,
            Payment.Status.PENDING,
        )

        self.assertIsNone(payment.paid_at)

        self.assertEqual(
            Payment.objects.filter(
                enrollment=enrollment
            ).count(),
            1,
        )

        self.assertEqual(
            Enrollment.objects.filter(
                student=self.student,
                course=self.course,
            ).count(),
            1,
        )

    # 5. Giảng viên không được đăng ký khóa học.

    def test_teacher_cannot_enroll(self):

        self.client.force_login(self.teacher)

        response = self.client.post(self.enroll_url)

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse("courses:course_list"),
        )

        self.assertFalse(
            Enrollment.objects.filter(
                student=self.teacher,
                course=self.course,
            ).exists()
        )

        self.assertFalse(
            Payment.objects.filter(
                student=self.teacher,
                course=self.course,
            ).exists()
        )