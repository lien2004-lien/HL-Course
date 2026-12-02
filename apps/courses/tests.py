from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass, Schedule
from apps.courses.templatetags.dinh_dang_tien import format_vnd
from apps.enrollments.models import Enrollment
from apps.notifications.models import Notification
from apps.payments.models import Payment


class ScheduleManagementTests(TestCase):

    def setUp(self):

        # ==========================================
        # 1. TẠO TÀI KHOẢN KIỂM THỬ
        # ==========================================

        self.admin = User.objects.create_user(
            username="admin01",
            email="admin01@example.com",
            password="StrongPass123",
            role="admin",
        )

        self.teacher = User.objects.create_user(
            username="teacher01",
            email="teacher@example.com",
            password="StrongPass123",
            role="teacher",
        )

        self.other_teacher = User.objects.create_user(
            username="teacher02",
            email="teacher02@example.com",
            password="StrongPass123",
            role="teacher",
        )

        self.student_paid = User.objects.create_user(
            username="student_paid",
            email="student_paid@example.com",
            password="StrongPass123",
            role="student",
        )

        self.student_unpaid = User.objects.create_user(
            username="student_unpaid",
            email="student_unpaid@example.com",
            password="StrongPass123",
            role="student",
        )

        # ==========================================
        # 2. TẠO KHÓA HỌC
        # ==========================================

        self.course_paid = Course.objects.create(
            title="Python nâng cao",
            description="Mô tả",
            teacher=self.teacher,
            price=1000000,
        )

        self.course_free = Course.objects.create(
            title="Workshop miễn phí",
            description="Mô tả",
            teacher=self.teacher,
            price=0,
        )

        # ==========================================
        # 3. TẠO LỚP HỌC
        # ==========================================

        self.class_paid = CourseClass.objects.create(
            name="PY01",
            course=self.course_paid,
            teacher=self.teacher,
            min_students=1,
            max_students=30,
        )

        self.class_free = CourseClass.objects.create(
            name="FREE01",
            course=self.course_free,
            teacher=self.teacher,
            min_students=1,
            max_students=30,
        )

        # ==========================================
        # 4. HỌC VIÊN ĐÃ THANH TOÁN
        # ==========================================

        self.enrollment_paid = Enrollment.objects.create(
            student=self.student_paid,
            course=self.course_paid,
            class_group=self.class_paid,
        )

        Payment.objects.create(
            student=self.student_paid,
            course=self.course_paid,
            enrollment=self.enrollment_paid,
            amount=1000000,
            status=Payment.Status.PAID,
        )

        # ==========================================
        # 5. HỌC VIÊN CHƯA THANH TOÁN
        # ==========================================

        self.enrollment_unpaid = Enrollment.objects.create(
            student=self.student_unpaid,
            course=self.course_paid,
            class_group=self.class_paid,
        )

        Payment.objects.create(
            student=self.student_unpaid,
            course=self.course_paid,
            enrollment=self.enrollment_unpaid,
            amount=1000000,
            status=Payment.Status.PENDING,
        )

        # ==========================================
        # 6. ĐĂNG KÝ KHÓA HỌC MIỄN PHÍ
        # ==========================================

        self.enrollment_free = Enrollment.objects.create(
            student=self.student_unpaid,
            course=self.course_free,
            class_group=self.class_free,
        )

        # Tạo thêm học viên để lớp miễn phí
        # đáp ứng điều kiện mở lớp hiện tại.

        self.free_class_member = User.objects.create_user(
            username="free_class_member",
            email="free_class_member@example.com",
            password="StrongPass123",
            role="student",
        )

        free_member_enrollment = Enrollment.objects.create(
            student=self.free_class_member,
            course=self.course_free,
            class_group=self.class_free,
        )

        Payment.objects.create(
            student=self.free_class_member,
            course=self.course_free,
            enrollment=free_member_enrollment,
            amount=0,
            status=Payment.Status.PAID,
        )

        # Kiểm tra dữ liệu đủ điều kiện mở lớp.

        self.assertTrue(self.class_paid.is_open)
        self.assertTrue(self.class_free.is_open)

    # ==========================================
    # DỮ LIỆU MẶC ĐỊNH TẠO LỊCH HỌC
    # ==========================================

    def _schedule_payload(self, **overrides):

        payload = {
            "class_group": self.class_paid.id,
            "teacher": self.teacher.id,
            "class_date": (
                date.today() + timedelta(days=1)
            ).isoformat(),
            "start_time": "18:00",
            "end_time": "20:00",
            "delivery_mode": "offline",
            "location": "P101",
            "meeting_link": "",
            "title": "Buổi học Python",
            "content": "Nội dung buổi học",
            "note": "",
            "status": "scheduled",
        }

        payload.update(overrides)

        return payload

    # ==========================================
    # TEST 01: ĐỊNH DẠNG TIỀN VIỆT NAM
    # ==========================================

    def test_vnd_filter_formats_thousands(self):

        self.assertEqual(
            format_vnd(1000),
            "1.000",
        )

        self.assertEqual(
            format_vnd("2500000"),
            "2.500.000",
        )

    # ==========================================
    # TEST 02: ADMIN TẠO THỜI KHÓA BIỂU
    # ==========================================

    def test_admin_can_create_schedule(self):

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("courses:admin_schedule_create"),
            self._schedule_payload(),
        )

        self.assertEqual(
            response.status_code,
            302,
        )

        self.assertEqual(
            Schedule.objects.count(),
            1,
        )

        schedule = Schedule.objects.first()

        self.assertEqual(
            schedule.class_group,
            self.class_paid,
        )

        self.assertEqual(
            schedule.teacher,
            self.teacher,
        )

        self.assertEqual(
            schedule.location,
            "P101",
        )

    # ==========================================
    # TEST 03: ADMIN CHỈNH SỬA VÀ HỦY LỊCH
    # ==========================================

    def test_admin_can_edit_and_cancel_schedule(self):

        schedule = Schedule.objects.create(
            class_group=self.class_paid,
            teacher=self.teacher,
            class_date=date.today() + timedelta(days=1),
            day_of_week="Thứ Hai",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P101",
            location="P101",
            title="Buổi đầu",
            status="scheduled",
        )

        self.client.force_login(self.admin)

        # Chỉnh sửa lịch học.

        edit_response = self.client.post(
            reverse(
                "courses:admin_schedule_edit",
                args=[schedule.id],
            ),
            self._schedule_payload(
                title="Buổi cập nhật",
                class_date=schedule.class_date.isoformat(),
            ),
        )

        self.assertEqual(
            edit_response.status_code,
            302,
        )

        schedule.refresh_from_db()

        self.assertEqual(
            schedule.title,
            "Buổi cập nhật",
        )

        # Hủy lịch học.

        cancel_response = self.client.post(
            reverse(
                "courses:admin_schedule_cancel",
                args=[schedule.id],
            ),
            {
                "reason": "Giảng viên bận",
            },
        )

        self.assertEqual(
            cancel_response.status_code,
            302,
        )

        schedule.refresh_from_db()

        self.assertEqual(
            schedule.status,
            Schedule.Status.CANCELLED,
        )

        self.assertEqual(
            schedule.cancelled_reason,
            "Giảng viên bận",
        )

    # ==========================================
    # TEST 04: PHÂN QUYỀN LỊCH GIẢNG VIÊN
    # ==========================================

    def test_teacher_can_only_view_assigned_schedules(self):

        schedule_date = date.today() + timedelta(days=1)

        own = Schedule.objects.create(
            class_group=self.class_paid,
            teacher=self.teacher,
            class_date=schedule_date,
            day_of_week="Thứ Hai",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P101",
            location="P101",
            title="Lịch của tôi",
            status="scheduled",
        )

        # Tạo lớp của giảng viên khác.

        other_class = CourseClass.objects.create(
            name="DJ01",
            course=self.course_paid,
            teacher=self.other_teacher,
            min_students=1,
            max_students=20,
        )

        # Tạo học viên đã thanh toán cho lớp thứ hai.

        other_student = User.objects.create_user(
            username="other_class_student",
            email="other_class_student@example.com",
            password="StrongPass123",
            role="student",
        )

        other_enrollment = Enrollment.objects.create(
            student=other_student,
            course=self.course_paid,
            class_group=other_class,
        )

        Payment.objects.create(
            student=other_student,
            course=self.course_paid,
            enrollment=other_enrollment,
            amount=1000000,
            status=Payment.Status.PAID,
        )

        # Cả hai lớp đều phải đủ điều kiện mở.

        self.assertTrue(self.class_paid.is_open)
        self.assertTrue(other_class.is_open)

        other_schedule = Schedule.objects.create(
            class_group=other_class,
            teacher=self.other_teacher,
            class_date=schedule_date,
            day_of_week="Thứ Hai",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P102",
            location="P102",
            title="Lịch người khác",
            status="scheduled",
        )

        # Lấy URL chi tiết từng buổi học.
        # Giao diện mới không hiển thị tiêu đề buổi học.

        own_url = reverse(
            "courses:schedule_detail",
            args=[own.id],
        )

        other_url = reverse(
            "courses:schedule_detail",
            args=[other_schedule.id],
        )

        # ------------------------------------------
        # KIỂM TRA GIẢNG VIÊN THỨ NHẤT
        # ------------------------------------------

        self.client.force_login(self.teacher)

        response = self.client.get(
            reverse("courses:teacher_schedule_list"),
            {
                "date": schedule_date.isoformat(),
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        # Có lịch của mình.

        self.assertContains(
            response,
            f'href="{own_url}"',
        )

        # Không có lịch giảng viên khác.

        self.assertNotContains(
            response,
            f'href="{other_url}"',
        )

        # Được truy cập chi tiết lịch của mình.

        response = self.client.get(own_url)

        self.assertEqual(
            response.status_code,
            200,
        )

        # Không được truy cập lịch giảng viên khác.

        response = self.client.get(other_url)

        self.assertEqual(
            response.status_code,
            403,
        )

        # ------------------------------------------
        # KIỂM TRA GIẢNG VIÊN THỨ HAI
        # ------------------------------------------

        self.client.force_login(self.other_teacher)

        response = self.client.get(
            reverse("courses:teacher_schedule_list"),
            {
                "date": schedule_date.isoformat(),
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        # Có lịch của giảng viên thứ hai.

        self.assertContains(
            response,
            f'href="{other_url}"',
        )

        # Không có lịch của giảng viên thứ nhất.

        self.assertNotContains(
            response,
            f'href="{own_url}"',
        )

        # Được truy cập chi tiết lịch của mình.

        response = self.client.get(other_url)

        self.assertEqual(
            response.status_code,
            200,
        )

        # Không được truy cập lịch giảng viên thứ nhất.

        response = self.client.get(own_url)

        self.assertEqual(
            response.status_code,
            403,
        )

    # ==========================================
    # TEST 05: PHÂN QUYỀN LỊCH HỌC VIÊN
    # ==========================================

    def test_student_paid_or_free_can_view_schedule_unpaid_cannot(
        self
    ):

        schedule_date = date.today() + timedelta(days=2)

        paid_schedule = Schedule.objects.create(
            class_group=self.class_paid,
            teacher=self.teacher,
            class_date=schedule_date,
            day_of_week="Thứ Ba",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P101",
            location="P101",
            title="Lịch trả phí",
            status="scheduled",
        )

        free_schedule = Schedule.objects.create(
            class_group=self.class_free,
            teacher=self.teacher,
            class_date=schedule_date,
            day_of_week="Thứ Ba",
            start_time="20:00",
            end_time="22:00",
            delivery_mode="online",
            meeting_link="https://meet.google.com/abc-defg-hij",
            title="Lịch miễn phí",
            status="scheduled",
        )

        self.assertTrue(self.class_paid.is_open)
        self.assertTrue(self.class_free.is_open)

        # Lấy URL chi tiết từng buổi học.

        paid_url = reverse(
            "courses:schedule_detail",
            args=[paid_schedule.id],
        )

        free_url = reverse(
            "courses:schedule_detail",
            args=[free_schedule.id],
        )

        # ------------------------------------------
        # HỌC VIÊN ĐÃ THANH TOÁN
        # ------------------------------------------

        self.client.force_login(self.student_paid)

        paid_response = self.client.get(
            reverse("courses:student_schedule_list"),
            {
                "date": schedule_date.isoformat(),
            },
        )

        self.assertEqual(
            paid_response.status_code,
            200,
        )

        # Có lịch của khóa học đã thanh toán.

        self.assertContains(
            paid_response,
            f'href="{paid_url}"',
        )

        # Không có lịch của lớp chưa đăng ký.

        self.assertNotContains(
            paid_response,
            f'href="{free_url}"',
        )

        # Được truy cập chi tiết lịch của mình.

        response = self.client.get(paid_url)

        self.assertEqual(
            response.status_code,
            200,
        )

        # Không được truy cập lịch lớp khác.

        response = self.client.get(free_url)

        self.assertEqual(
            response.status_code,
            403,
        )

        # ------------------------------------------
        # HỌC VIÊN CHƯA THANH TOÁN KHÓA TRẢ PHÍ
        # ------------------------------------------

        self.client.force_login(self.student_unpaid)

        unpaid_response = self.client.get(
            reverse("courses:student_schedule_list"),
            {
                "date": schedule_date.isoformat(),
            },
        )

        self.assertEqual(
            unpaid_response.status_code,
            200,
        )

        # Không được xem lịch khóa chưa thanh toán.

        self.assertNotContains(
            unpaid_response,
            f'href="{paid_url}"',
        )

        # Được xem lịch lớp miễn phí đã đăng ký.

        self.assertContains(
            unpaid_response,
            f'href="{free_url}"',
        )

        # Không được truy cập trực tiếp lịch
        # của khóa học chưa thanh toán.

        response = self.client.get(paid_url)

        self.assertEqual(
            response.status_code,
            403,
        )

        # Được truy cập trực tiếp lịch lớp miễn phí.

        response = self.client.get(free_url)

        self.assertEqual(
            response.status_code,
            200,
        )

    # ==========================================
    # TEST 06: PHÁT HIỆN TRÙNG LỊCH
    # ==========================================

    def test_detect_teacher_class_and_room_conflicts(self):

        base_date = date.today() + timedelta(days=5)

        Schedule.objects.create(
            class_group=self.class_paid,
            teacher=self.teacher,
            class_date=base_date,
            day_of_week="Thứ Sáu",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P201",
            location="P201",
            title="Lịch gốc",
            status="scheduled",
        )

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("courses:admin_schedule_create"),
            self._schedule_payload(
                class_date=base_date.isoformat(),
                start_time="19:00",
                end_time="21:00",
                location="P201",
            ),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        # Kiểm tra trùng lịch giảng viên.

        self.assertContains(
            response,
            "đang bận",
        )

        # Kiểm tra trùng lịch lớp học.

        self.assertContains(
            response,
            "đã có buổi học trùng giờ",
        )

        # Kiểm tra trùng phòng học.

        self.assertContains(
            response,
            "Phòng/địa điểm",
        )

        # Không tạo thêm lịch bị trùng.

        self.assertEqual(
            Schedule.objects.count(),
            1,
        )

    # ==========================================
    # TEST 07: HOÀN TÁC LỊCH ĐỊNH KỲ BỊ TRÙNG
    # ==========================================

    def test_recurring_schedule_transaction_rolls_back_on_conflict(
        self
    ):

        today = date.today()

        start_date = today + timedelta(
            days=(7 - today.weekday()) % 7
        )

        end_date = start_date + timedelta(days=7)

        Schedule.objects.create(
            class_group=self.class_paid,
            teacher=self.teacher,
            class_date=start_date,
            day_of_week="Thứ Hai",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P301",
            location="P301",
            title="Xung đột",
            status="scheduled",
        )

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                "courses:admin_schedule_create_recurring"
            ),
            {
                "class_group": self.class_paid.id,
                "teacher": self.teacher.id,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "weekdays": ["0", "2"],
                "start_time": "18:00",
                "end_time": "20:00",
                "delivery_mode": "offline",
                "location": "P301",
                "meeting_link": "",
                "title": "Lịch định kỳ",
                "content": "Nội dung",
                "note": "",
            },
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "trùng",
        )

        # Không tạo thêm lịch định kỳ nào
        # khi phát hiện xung đột.

        self.assertEqual(
            Schedule.objects.count(),
            1,
        )

    # ==========================================
    # TEST 08: THÔNG BÁO ĐÚNG NGƯỜI NHẬN
    # ==========================================

    def test_notifications_created_for_teacher_and_paid_students(
        self
    ):

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("courses:admin_schedule_create"),
            self._schedule_payload(),
        )

        self.assertEqual(
            response.status_code,
            302,
        )

        notifications = Notification.objects.all()

        recipient_ids = set(
            notifications.values_list(
                "recipient_id",
                flat=True,
            )
        )

        # Giảng viên phải nhận thông báo.

        self.assertIn(
            self.teacher.id,
            recipient_ids,
        )

        # Học viên đã thanh toán phải nhận thông báo.

        self.assertIn(
            self.student_paid.id,
            recipient_ids,
        )

        # Học viên chưa thanh toán không được nhận.

        self.assertNotIn(
            self.student_unpaid.id,
            recipient_ids,
        )

        # Học viên thuộc lớp khác không được nhận.

        self.assertNotIn(
            self.free_class_member.id,
            recipient_ids,
        )

    # ==========================================
    # TEST 09: NGĂN NGƯỜI KHÔNG PHẢI ADMIN SỬA LỊCH
    # ==========================================

    def test_non_admin_cannot_modify_schedule(self):

        schedule = Schedule.objects.create(
            class_group=self.class_paid,
            teacher=self.teacher,
            class_date=date.today() + timedelta(days=1),
            day_of_week="Thứ Hai",
            start_time="18:00",
            end_time="20:00",
            delivery_mode="offline",
            room="P101",
            location="P101",
            title="Buổi học",
            status="scheduled",
        )

        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse(
                "courses:admin_schedule_cancel",
                args=[schedule.id],
            ),
            {
                "reason": "Không được phép",
            },
        )

        self.assertEqual(
            response.status_code,
            403,
        )

        schedule.refresh_from_db()

        self.assertEqual(
            schedule.status,
            Schedule.Status.SCHEDULED,
        )