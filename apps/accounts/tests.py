from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class RegisterFlowTests(TestCase):
    def test_student_register_redirects_to_login_and_does_not_auto_login(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "student01",
                "email": "student01@example.com",
                "first_name": "Nguyen",
                "last_name": "An",
                "role": "student",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertFalse(response.wsgi_request.user.is_authenticated)


class TeacherEnrollmentFilterTests(TestCase):
    def test_teacher_can_filter_enrollments_by_course_and_student(self):
        teacher = User.objects.create_user(
            username="teacher01",
            password="StrongPass123",
            role="teacher",
        )
        student_one = User.objects.create_user(
            username="student01",
            password="StrongPass123",
            role="student",
        )
        student_two = User.objects.create_user(
            username="student02",
            password="StrongPass123",
            role="student",
        )

        course_one = Course.objects.create(
            title="Python cơ bản",
            description="Khóa học Python",
            teacher=teacher,
            price=0,
        )
        course_two = Course.objects.create(
            title="Django nâng cao",
            description="Khóa học Django",
            teacher=teacher,
            price=0,
        )

        class_one = CourseClass.objects.create(
            name="Lớp Python 01",
            course=course_one,
            teacher=teacher,
            min_students=1,
            max_students=20,
        )
        class_two = CourseClass.objects.create(
            name="Lớp Django 01",
            course=course_two,
            teacher=teacher,
            min_students=1,
            max_students=20,
        )

        enrollment_one = Enrollment.objects.create(
            student=student_one,
            course=course_one,
            class_group=class_one,
        )
        enrollment_two = Enrollment.objects.create(
            student=student_two,
            course=course_two,
            class_group=class_two,
        )

        Payment.objects.create(
            student=student_one,
            course=course_one,
            enrollment=enrollment_one,
            amount=0,
            status=Payment.Status.PAID,
        )
        Payment.objects.create(
            student=student_two,
            course=course_two,
            enrollment=enrollment_two,
            amount=0,
            status=Payment.Status.PAID,
        )

        self.client.force_login(teacher)

        response = self.client.get(
            reverse("accounts:teacher_dashboard"),
            {
                "course_id": course_one.id,
                "student_id": student_one.id,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Python cơ bản")
        self.assertContains(response, student_one.username)
        self.assertEqual(list(response.context["filtered_enrollments"]), [enrollment_one])
        self.assertNotIn(student_two, [item.student for item in response.context["filtered_enrollments"]])


class PaymentProofTests(TestCase):
    def test_student_can_upload_payment_proof_and_confirm_payment(self):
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
            reverse("payments:payment_detail", args=[payment.id]),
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

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("accounts:student_dashboard"))
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertTrue(payment.payment_proof)
