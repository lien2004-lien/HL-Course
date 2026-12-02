from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connections
from django.test import TransactionTestCase

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.courses.phan_lop import assign_enrollment_to_class
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


class ConcurrentClassAssignmentTests(TransactionTestCase):
    """
    Kiểm thử phân lớp đồng thời trên MySQL.

    Tình huống:
    - Lớp 01 có 9 học viên đã thanh toán.
    - Hai học viên mới được phân lớp đồng thời.
    - Lớp 01 chỉ được có tối đa 10 học viên.
    - Học viên còn lại được chuyển sang Lớp 02.
    """

    def setUp(self):

        # 1. Tạo giảng viên.

        self.teacher = User.objects.create_user(
            username="teacher_concurrent",
            email="teacher_concurrent@example.com",
            password="StrongPass123",
            role="teacher",
        )

        # 2. Tạo khóa học.

        self.course = Course.objects.create(
            title="Kiểm thử phân lớp đồng thời",
            description="Kiểm tra giới hạn sĩ số lớp",
            teacher=self.teacher,
            price=500000,
        )

        # 3. Tạo lớp học đầu tiên.

        self.first_class = CourseClass.objects.create(
            name="Lớp 01",
            course=self.course,
            teacher=self.teacher,
            min_students=5,
            max_students=10,
            is_active=True,
        )

        # 4. Tạo 9 học viên đã thanh toán.

        for number in range(9):

            student = User.objects.create_user(
                username=f"existing_student_{number}",
                email=f"existing_student_{number}@example.com",
                password="StrongPass123",
                role="student",
            )

            enrollment = Enrollment.objects.create(
                student=student,
                course=self.course,
                class_group=self.first_class,
            )

            Payment.objects.create(
                student=student,
                course=self.course,
                enrollment=enrollment,
                amount=500000,
                status=Payment.Status.PAID,
            )

        self.assertEqual(
            self.first_class.student_count,
            9,
        )

        self.assertTrue(self.first_class.is_open)
        self.assertFalse(self.first_class.is_full)

    # 5. Tạo học viên mới đã thanh toán.

    def create_paid_enrollment(self, number):

        student = User.objects.create_user(
            username=f"concurrent_student_{number}",
            email=f"concurrent_student_{number}@example.com",
            password="StrongPass123",
            role="student",
        )

        enrollment = Enrollment.objects.create(
            student=student,
            course=self.course,
        )

        Payment.objects.create(
            student=student,
            course=self.course,
            enrollment=enrollment,
            amount=500000,
            status=Payment.Status.PAID,
        )

        return enrollment

    # 6. Hàm chạy phân lớp trong thread.

    @staticmethod
    def assign_in_thread(enrollment_id, barrier):

        close_old_connections()

        try:

            barrier.wait(timeout=10)

            enrollment = Enrollment.objects.get(
                pk=enrollment_id,
            )

            class_group = assign_enrollment_to_class(
                enrollment
            )

            if class_group is None:
                return None

            return class_group.pk

        finally:

            connections.close_all()

    # 7. Kiểm thử hai học viên phân lớp đồng thời.

    def test_two_students_cannot_exceed_class_capacity(self):

        first_enrollment = self.create_paid_enrollment(1)
        second_enrollment = self.create_paid_enrollment(2)

        barrier = Barrier(2)

        with ThreadPoolExecutor(max_workers=2) as executor:

            future_1 = executor.submit(
                self.assign_in_thread,
                first_enrollment.pk,
                barrier,
            )

            future_2 = executor.submit(
                self.assign_in_thread,
                second_enrollment.pk,
                barrier,
            )

            class_id_1 = future_1.result(timeout=30)
            class_id_2 = future_2.result(timeout=30)

        # 8. Kiểm tra kết quả phân lớp.

        first_enrollment.refresh_from_db()
        second_enrollment.refresh_from_db()
        self.first_class.refresh_from_db()

        self.assertIsNotNone(class_id_1)
        self.assertIsNotNone(class_id_2)

        self.assertIsNotNone(
            first_enrollment.class_group_id
        )

        self.assertIsNotNone(
            second_enrollment.class_group_id
        )

        self.assertEqual(
            first_enrollment.class_group_id,
            class_id_1,
        )

        self.assertEqual(
            second_enrollment.class_group_id,
            class_id_2,
        )

        # Hai học viên phải thuộc hai lớp khác nhau.

        self.assertNotEqual(class_id_1, class_id_2)

        # 9. Lớp đầu không vượt quá 10 học viên.

        self.assertEqual(
            self.first_class.student_count,
            10,
        )

        self.assertTrue(self.first_class.is_full)
        self.assertTrue(self.first_class.is_open)
        self.assertFalse(
            self.first_class.can_accept_students
        )

        # 10. Hệ thống phải tạo lớp thứ hai.

        classes = CourseClass.objects.filter(
            course=self.course,
        ).order_by("id")

        self.assertEqual(
            classes.count(),
            2,
        )

        second_class = classes.exclude(
            pk=self.first_class.pk
        ).get()

        self.assertEqual(
            second_class.name,
            "Lớp 02",
        )

        self.assertEqual(
            second_class.student_count,
            1,
        )

        self.assertTrue(second_class.is_waiting)
        self.assertFalse(second_class.is_open)
        self.assertEqual(second_class.students_needed, 4)

        self.assertEqual(
            second_class.teacher_id,
            self.teacher.id,
        )

        self.assertEqual(
            {class_id_1, class_id_2},
            {self.first_class.pk, second_class.pk},
        )

        # 11. Không lớp nào vượt sĩ số.

        for class_group in classes:

            self.assertLessEqual(
                class_group.student_count,
                class_group.max_students,
            )

        # 12. Không tạo tên lớp trùng.

        class_names = list(
            classes.values_list(
                "name",
                flat=True,
            )
        )

        self.assertEqual(
            len(class_names),
            len(set(class_names)),
        )

        # 13. Tổng số học viên đã phân lớp phải là 11.

        self.assertEqual(
            sum(
                class_group.student_count
                for class_group in classes
            ),
            11,
        )