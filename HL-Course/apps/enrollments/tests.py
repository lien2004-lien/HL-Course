
from django.test import TestCase

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.courses.phan_lop import assign_enrollment_to_class
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class AutoClassAssignmentTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_user(
            username="teacher_assignment",
            password="StrongPass123",
            role="teacher",
        )

        cls.course = Course.objects.create(
            title="Python cơ bản",
            description="Khóa học Python",
            teacher=cls.teacher,
            price=500000,
        )

    def create_student_payment(self, number, status):
        student = User.objects.create_user(
            username=f"student_{number}",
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
            status=status,
        )

        return enrollment, payment

    def test_pending_payment_cannot_join_class(self):
        enrollment, payment = self.create_student_payment(
            1, Payment.Status.PENDING
        )

        result = assign_enrollment_to_class(enrollment)

        enrollment.refresh_from_db()

        self.assertIsNone(result)
        self.assertIsNone(enrollment.class_group)

    def test_paid_payment_is_assigned_to_class(self):
        enrollment, payment = self.create_student_payment(
            2, Payment.Status.PAID
        )

        result = assign_enrollment_to_class(enrollment)

        enrollment.refresh_from_db()

        self.assertIsNotNone(result)
        self.assertEqual(enrollment.class_group, result)

    def test_same_student_not_assigned_twice(self):
        enrollment, payment = self.create_student_payment(
            3, Payment.Status.PAID
        )

        first_class = assign_enrollment_to_class(enrollment)
        second_class = assign_enrollment_to_class(enrollment)

        self.assertEqual(first_class, second_class)
        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

    def test_new_class_created_when_first_class_full(self):
        first_class = CourseClass.objects.create(
            name="Lớp 01",
            course=self.course,
            teacher=self.teacher,
            min_students=5,
            max_students=10,
        )

        for number in range(10, 20):
            enrollment, payment = self.create_student_payment(
                number, Payment.Status.PAID
            )

            assign_enrollment_to_class(enrollment)

        self.assertEqual(first_class.student_count, 10)

        enrollment, payment = self.create_student_payment(
            20, Payment.Status.PAID
        )

        second_class = assign_enrollment_to_class(enrollment)

        self.assertNotEqual(first_class.id, second_class.id)
        self.assertEqual(second_class.student_count, 1)

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            2,
        )
