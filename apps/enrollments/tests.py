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
            email="teacher_assignment@example.com",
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
            email=f"student_{number}@example.com",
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

    # TC01: Chưa thanh toán thì không được phân lớp.

    def test_pending_payment_cannot_join_class(self):
        enrollment, payment = self.create_student_payment(
            1, Payment.Status.PENDING
        )

        result = assign_enrollment_to_class(enrollment)

        enrollment.refresh_from_db()

        self.assertIsNone(result)
        self.assertIsNone(enrollment.class_group)

    # TC02: Đã thanh toán thì được phân lớp.

    def test_paid_payment_is_assigned_to_class(self):
        enrollment, payment = self.create_student_payment(
            2, Payment.Status.PAID
        )

        result = assign_enrollment_to_class(enrollment)

        enrollment.refresh_from_db()

        self.assertIsNotNone(result)
        self.assertEqual(enrollment.class_group, result)
        self.assertEqual(result.student_count, 1)
        self.assertTrue(result.is_waiting)
        self.assertFalse(result.is_open)

    # TC03: Không phân lớp trùng cho một học viên.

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

        self.assertEqual(first_class.student_count, 1)

    # TC04: Tạo lớp mới khi lớp cũ đã đầy.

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

            result = assign_enrollment_to_class(enrollment)

            self.assertEqual(result.id, first_class.id)

        self.assertEqual(first_class.student_count, 10)
        self.assertTrue(first_class.is_full)
        self.assertTrue(first_class.is_open)
        self.assertFalse(first_class.can_accept_students)

        enrollment, payment = self.create_student_payment(
            20, Payment.Status.PAID
        )

        second_class = assign_enrollment_to_class(enrollment)

        self.assertIsNotNone(second_class)
        self.assertNotEqual(first_class.id, second_class.id)
        self.assertEqual(second_class.name, "Lớp 02")
        self.assertEqual(second_class.student_count, 1)
        self.assertTrue(second_class.is_waiting)
        self.assertFalse(second_class.is_open)

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            2,
        )

    # TC05: Lớp có từ 1 đến 4 học viên chưa được mở.

    def test_class_waits_until_minimum_students(self):
        first_class = None

        for number in range(1, 5):
            enrollment, payment = self.create_student_payment(
                number, Payment.Status.PAID
            )

            result = assign_enrollment_to_class(enrollment)

            self.assertIsNotNone(result)

            if first_class is None:
                first_class = result

            self.assertEqual(result.id, first_class.id)
            self.assertEqual(result.student_count, number)
            self.assertTrue(result.is_active)
            self.assertTrue(result.is_waiting)
            self.assertFalse(result.is_open)
            self.assertTrue(result.can_accept_students)
            self.assertEqual(result.students_needed, 5 - number)

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

    # TC06: Tự động mở lớp khi đủ 5 học viên.

    def test_class_opens_at_minimum_students(self):
        first_class = None

        for number in range(1, 6):
            enrollment, payment = self.create_student_payment(
                number, Payment.Status.PAID
            )

            result = assign_enrollment_to_class(enrollment)

            self.assertIsNotNone(result)

            if first_class is None:
                first_class = result

            self.assertEqual(result.id, first_class.id)

        first_class.refresh_from_db()

        self.assertEqual(first_class.student_count, 5)
        self.assertTrue(first_class.is_open)
        self.assertFalse(first_class.is_waiting)
        self.assertFalse(first_class.is_full)
        self.assertTrue(first_class.can_accept_students)
        self.assertEqual(first_class.students_needed, 0)

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            1,
        )

    # TC07: Thanh toán chờ duyệt không được tính vào sĩ số.

    def test_pending_payment_does_not_increase_class_size(self):
        enrollment, payment = self.create_student_payment(
            1, Payment.Status.PAID
        )

        class_group = assign_enrollment_to_class(enrollment)

        self.assertIsNotNone(class_group)
        self.assertEqual(class_group.student_count, 1)

        pending_enrollment, pending_payment = (
            self.create_student_payment(
                2, Payment.Status.PENDING
            )
        )

        result = assign_enrollment_to_class(
            pending_enrollment
        )

        pending_enrollment.refresh_from_db()
        class_group.refresh_from_db()

        self.assertIsNone(result)
        self.assertIsNone(pending_enrollment.class_group)
        self.assertEqual(class_group.student_count, 1)
        self.assertFalse(class_group.is_open)

    # TC08: Lớp đã đóng không nhận thêm học viên.

    def test_closed_class_cannot_accept_new_students(self):
        first_class = None

        for number in range(1, 6):
            enrollment, payment = self.create_student_payment(
                number, Payment.Status.PAID
            )

            result = assign_enrollment_to_class(enrollment)

            self.assertIsNotNone(result)

            if first_class is None:
                first_class = result

            self.assertEqual(result.id, first_class.id)

        self.assertTrue(first_class.is_open)

        first_class.is_active = False

        first_class.save(
            update_fields=["is_active"]
        )

        self.assertFalse(first_class.is_open)
        self.assertFalse(first_class.is_waiting)
        self.assertFalse(first_class.can_accept_students)
        self.assertEqual(first_class.student_count, 5)

        enrollment, payment = self.create_student_payment(
            6, Payment.Status.PAID
        )

        second_class = assign_enrollment_to_class(enrollment)

        self.assertIsNotNone(second_class)
        self.assertNotEqual(first_class.id, second_class.id)
        self.assertEqual(second_class.name, "Lớp 02")
        self.assertEqual(second_class.student_count, 1)
        self.assertTrue(second_class.is_waiting)

        self.assertEqual(first_class.student_count, 5)

        self.assertEqual(
            CourseClass.objects.filter(
                course=self.course
            ).count(),
            2,
        )