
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

        # ==========================================
        # 1. TẠO GIẢNG VIÊN
        # ==========================================

        self.teacher = User.objects.create_user(
            username="teacher_concurrent",
            password="StrongPass123",
            role="teacher",
        )

        # ==========================================
        # 2. TẠO KHÓA HỌC
        # ==========================================

        self.course = Course.objects.create(
            title="Kiểm thử phân lớp đồng thời",
            description="Kiểm tra giới hạn sĩ số lớp",
            teacher=self.teacher,
            price=500000,
        )

        # ==========================================
        # 3. TẠO LỚP HỌC ĐẦU TIÊN
        # ==========================================

        self.first_class = CourseClass.objects.create(
            name="Lớp 01",
            course=self.course,
            teacher=self.teacher,
            min_students=5,
            max_students=10,
            is_active=True,
        )

        # ==========================================
        # 4. TẠO 9 HỌC VIÊN ĐÃ THANH TOÁN
        # ==========================================

        for number in range(9):

            student = User.objects.create_user(
                username=f"existing_student_{number}",
                password="StrongPass123",
                role="student",
            )

            enrollment = Enrollment.objects.create(
                student=student,
                course=self.course,
                class_group=self.first_class,
            )

            # Quan trọng:
            # CourseClass.student_count chỉ tính
            # Enrollment có Payment status="paid".
            Payment.objects.create(
                student=student,
                course=self.course,
                enrollment=enrollment,
                amount=500000,
                status=Payment.Status.PAID,
            )

        # Xác nhận dữ liệu ban đầu đúng.
        self.assertEqual(
            self.first_class.student_count,
            9,
        )

    # ==========================================
    # 5. TẠO HỌC VIÊN MỚI ĐÃ THANH TOÁN
    # ==========================================

    def create_paid_enrollment(self, number):

        student = User.objects.create_user(
            username=f"concurrent_student_{number}",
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

    # ==========================================
    # 6. HÀM CHẠY PHÂN LỚP TRONG THREAD
    # ==========================================

    @staticmethod
    def assign_in_thread(enrollment_id, barrier):

        # Mỗi thread sử dụng kết nối riêng.
        close_old_connections()

        try:

            # Hai thread bắt đầu gần như cùng lúc.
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

            # Đóng kết nối của thread sau khi xử lý.
            connections.close_all()

    # ==========================================
    # 7. KIỂM THỬ HAI HỌC VIÊN ĐỒNG THỜI
    # ==========================================

    def test_two_students_cannot_exceed_class_capacity(self):

        # Tạo 2 học viên mới đã thanh toán.
        first_enrollment = self.create_paid_enrollment(1)
        second_enrollment = self.create_paid_enrollment(2)

        # Đồng bộ thời điểm bắt đầu hai thread.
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

        # ==========================================
        # 8. KIỂM TRA KẾT QUẢ PHÂN LỚP
        # ==========================================

        first_enrollment.refresh_from_db()
        second_enrollment.refresh_from_db()
        self.first_class.refresh_from_db()

        # Cả hai học viên đều phải được phân lớp.
        self.assertIsNotNone(class_id_1)
        self.assertIsNotNone(class_id_2)

        self.assertIsNotNone(
            first_enrollment.class_group_id
        )
        self.assertIsNotNone(
            second_enrollment.class_group_id
        )

        # ==========================================
        # 9. LỚP ĐẦU KHÔNG VƯỢT QUÁ 10 HỌC VIÊN
        # ==========================================

        self.assertEqual(
            self.first_class.student_count,
            10,
        )

        # ==========================================
        # 10. HỆ THỐNG PHẢI TẠO LỚP THỨ HAI
        # ==========================================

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
            second_class.student_count,
            1,
        )

        # ==========================================
        # 11. KHÔNG LỚP NÀO VƯỢT SĨ SỐ
        # ==========================================

        for class_group in classes:

            self.assertLessEqual(
                class_group.student_count,
                class_group.max_students,
            )

        # ==========================================
        # 12. KHÔNG TẠO TÊN LỚP TRÙNG
        # ==========================================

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
