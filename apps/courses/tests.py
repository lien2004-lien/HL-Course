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
		self.admin = User.objects.create_user(
			username="admin01",
			password="StrongPass123",
			role="admin",
		)
		self.teacher = User.objects.create_user(
			username="teacher01",
			password="StrongPass123",
			role="teacher",
			email="teacher@example.com",
		)
		self.other_teacher = User.objects.create_user(
			username="teacher02",
			password="StrongPass123",
			role="teacher",
		)
		self.student_paid = User.objects.create_user(
			username="student_paid",
			password="StrongPass123",
			role="student",
		)
		self.student_unpaid = User.objects.create_user(
			username="student_unpaid",
			password="StrongPass123",
			role="student",
		)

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

		self.enrollment_free = Enrollment.objects.create(
			student=self.student_unpaid,
			course=self.course_free,
			class_group=self.class_free,
		)

	def _schedule_payload(self, **overrides):
		payload = {
			"class_group": self.class_paid.id,
			"teacher": self.teacher.id,
			"class_date": (date.today() + timedelta(days=1)).isoformat(),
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

	def test_vnd_filter_formats_thousands(self):
		self.assertEqual(format_vnd(1000), "1.000")
		self.assertEqual(format_vnd("2500000"), "2.500.000")

	def test_admin_can_create_schedule(self):
		self.client.force_login(self.admin)
		response = self.client.post(
			reverse("courses:admin_schedule_create"),
			self._schedule_payload(),
		)

		self.assertEqual(response.status_code, 302)
		self.assertEqual(Schedule.objects.count(), 1)
		schedule = Schedule.objects.first()
		self.assertEqual(schedule.class_group, self.class_paid)
		self.assertEqual(schedule.teacher, self.teacher)
		self.assertEqual(schedule.location, "P101")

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

		edit_response = self.client.post(
			reverse("courses:admin_schedule_edit", args=[schedule.id]),
			self._schedule_payload(title="Buổi cập nhật", class_date=schedule.class_date.isoformat()),
		)
		self.assertEqual(edit_response.status_code, 302)

		schedule.refresh_from_db()
		self.assertEqual(schedule.title, "Buổi cập nhật")

		cancel_response = self.client.post(
			reverse("courses:admin_schedule_cancel", args=[schedule.id]),
			{"reason": "Giảng viên bận"},
		)
		self.assertEqual(cancel_response.status_code, 302)

		schedule.refresh_from_db()
		self.assertEqual(schedule.status, Schedule.Status.CANCELLED)
		self.assertEqual(schedule.cancelled_reason, "Giảng viên bận")

	def test_teacher_can_only_view_assigned_schedules(self):
		own = Schedule.objects.create(
			class_group=self.class_paid,
			teacher=self.teacher,
			class_date=date.today() + timedelta(days=1),
			day_of_week="Thứ Hai",
			start_time="18:00",
			end_time="20:00",
			delivery_mode="offline",
			room="P101",
			location="P101",
			title="Lịch của tôi",
			status="scheduled",
		)
		other_class = CourseClass.objects.create(
			name="DJ01",
			course=self.course_paid,
			teacher=self.other_teacher,
			min_students=1,
			max_students=20,
		)
		Schedule.objects.create(
			class_group=other_class,
			teacher=self.other_teacher,
			class_date=date.today() + timedelta(days=1),
			day_of_week="Thứ Hai",
			start_time="18:00",
			end_time="20:00",
			delivery_mode="offline",
			room="P102",
			location="P102",
			title="Lịch người khác",
			status="scheduled",
		)

		self.client.force_login(self.teacher)
		response = self.client.get(reverse("courses:teacher_schedule_list"))
		self.assertEqual(response.status_code, 200)
		self.assertContains(response, own.title)
		self.assertNotContains(response, "Lịch người khác")

	def test_student_paid_or_free_can_view_schedule_unpaid_cannot(self):
		paid_schedule = Schedule.objects.create(
			class_group=self.class_paid,
			teacher=self.teacher,
			class_date=date.today() + timedelta(days=2),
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
			class_date=date.today() + timedelta(days=3),
			day_of_week="Thứ Tư",
			start_time="18:00",
			end_time="20:00",
			delivery_mode="online",
			meeting_link="https://meet.google.com/abc-defg-hij",
			title="Lịch miễn phí",
			status="scheduled",
		)

		self.client.force_login(self.student_paid)
		paid_response = self.client.get(reverse("courses:student_schedule_list"))
		self.assertContains(paid_response, paid_schedule.title)
		self.assertNotContains(paid_response, free_schedule.title)

		self.client.force_login(self.student_unpaid)
		unpaid_response = self.client.get(reverse("courses:student_schedule_list"))
		self.assertNotContains(unpaid_response, paid_schedule.title)
		self.assertContains(unpaid_response, free_schedule.title)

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
			self._schedule_payload(class_date=base_date.isoformat(), start_time="19:00", end_time="21:00", location="P201"),
		)

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "đang bận")
		self.assertContains(response, "đã có buổi học trùng giờ")
		self.assertContains(response, "Phòng/địa điểm")
		self.assertEqual(Schedule.objects.count(), 1)

	def test_recurring_schedule_transaction_rolls_back_on_conflict(self):
		today = date.today()
		start_date = today + timedelta(days=(7 - today.weekday()) % 7)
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
			reverse("courses:admin_schedule_create_recurring"),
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

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, "trùng")
		self.assertEqual(Schedule.objects.count(), 1)

	def test_notifications_created_for_teacher_and_paid_students(self):
		self.client.force_login(self.admin)
		response = self.client.post(
			reverse("courses:admin_schedule_create"),
			self._schedule_payload(),
		)

		self.assertEqual(response.status_code, 302)
		notifications = Notification.objects.all()
		recipient_ids = set(notifications.values_list("recipient_id", flat=True))

		self.assertIn(self.teacher.id, recipient_ids)
		self.assertIn(self.student_paid.id, recipient_ids)
		self.assertNotIn(self.student_unpaid.id, recipient_ids)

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
			reverse("courses:admin_schedule_cancel", args=[schedule.id]),
			{"reason": "Không được phép"},
		)

		self.assertEqual(response.status_code, 403)
		schedule.refresh_from_db()
		self.assertEqual(schedule.status, Schedule.Status.SCHEDULED)
