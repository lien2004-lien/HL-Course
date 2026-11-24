
from django.core.exceptions import ValidationError
from django.db import models
from apps.accounts.models import User

from django.utils import timezone

# ==========================================
# 1. KHÓA HỌC
# ==========================================

class Course(models.Model):

    title = models.CharField(
        max_length=200,
        verbose_name="tên khóa học",
    )

    description = models.TextField(
        verbose_name="mô tả",
    )

    # Ảnh đại diện khóa học
    image = models.ImageField(
        upload_to="courses/",
        null=True,
        blank=True,
        verbose_name="ảnh khóa học",
    )

    price = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=0,
        verbose_name="học phí",
    )

    teacher = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={"role": "teacher"},
        related_name="courses",
        verbose_name="giảng viên",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="đang hoạt động",
    )

    class Meta:
        verbose_name = "khóa học"
        verbose_name_plural = "khóa học"

    def __str__(self):
        return self.title


# ==========================================
# 2. LỚP HỌC
# ==========================================

class CourseClass(models.Model):

    name = models.CharField(
        max_length=100,
        verbose_name="tên lớp",
    )

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="classes",
        verbose_name="khóa học",
    )

    teacher = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teaching_classes",
        limit_choices_to={"role": "teacher"},
        verbose_name="giảng viên",
    )

    min_students = models.PositiveIntegerField(
        default=5,
        verbose_name="sĩ số tối thiểu",
    )

    max_students = models.PositiveIntegerField(
        default=10,
        verbose_name="sĩ số tối đa",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="đang hoạt động",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="ngày tạo",
    )

    class Meta:
        verbose_name = "lớp học"
        verbose_name_plural = "lớp học"

    def __str__(self):
        return f"{self.course.title} - {self.name}"

    @property
    def student_count(self):
        return self.enrollments.filter(
            payment__status="paid"
        ).count()

    @property
    def is_full(self):
        return self.student_count >= self.max_students

    @property
    def paid_enrollments(self):
        return self.enrollments.filter(
            payment__status="paid"
        ).select_related(
            "student"
        )


# ==========================================
# 3. LỊCH HỌC
# ==========================================

class Schedule(models.Model):

    class DeliveryMode(models.TextChoices):
        OFFLINE = "offline", "Trực tiếp"
        ONLINE = "online", "Trực tuyến"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Sắp diễn ra"
        COMPLETED = "completed", "Đã hoàn thành"
        CANCELLED = "cancelled", "Đã hủy"

    class_group = models.ForeignKey(
        CourseClass,
        on_delete=models.CASCADE,
        related_name="schedules",
        verbose_name="lớp học",
    )

    teacher = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teaching_schedules",
        limit_choices_to={"role": "teacher"},
        verbose_name="giảng viên phụ trách",
    )

    class_date = models.DateField(
        null=True,
        blank=True,
        db_index=True,
        verbose_name="ngày học",
    )

    day_of_week = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="thứ trong tuần",
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    room = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="phòng học",
    )

    delivery_mode = models.CharField(
        max_length=20,
        choices=DeliveryMode.choices,
        default=DeliveryMode.OFFLINE,
        verbose_name="hình thức học",
    )

    location = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="địa điểm học",
    )

    meeting_link = models.URLField(
        blank=True,
        verbose_name="liên kết học trực tuyến",
    )

    title = models.CharField(
        max_length=200,
        default="Buổi học",
        verbose_name="tiêu đề buổi học",
    )

    content = models.TextField(
        blank=True,
        verbose_name="nội dung buổi học",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
        db_index=True,
        verbose_name="trạng thái buổi học",
    )

    cancelled_reason = models.TextField(
        blank=True,
        verbose_name="lý do hủy",
    )

    note = models.TextField(
        blank=True,
        verbose_name="ghi chú",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="ngày tạo",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="ngày cập nhật",
    )

    class Meta:
        verbose_name = "lịch học"
        verbose_name_plural = "lịch học"
        ordering = ["class_date", "start_time", "id"]
        indexes = [
            models.Index(fields=["class_group", "class_date"]),
            models.Index(fields=["teacher", "class_date"]),
            models.Index(fields=["status", "class_date"]),
        ]

    def __str__(self):
        if self.class_date:
            return (
                f"{self.class_group} - "
                f"{self.class_date.strftime('%d/%m/%Y')} "
                f"{self.start_time}-{self.end_time}"
            )

        return (
            f"{self.class_group} - "
            f"{self.day_of_week} "
            f"{self.start_time}-{self.end_time}"
        )

    @property
    def display_weekday(self):
        """Trả về thứ trong tuần bằng tiếng Việt."""
        if not self.class_date:
            return self.day_of_week or "Chưa xác định"

        weekdays = {
            0: "Thứ Hai",
            1: "Thứ Ba",
            2: "Thứ Tư",
            3: "Thứ Năm",
            4: "Thứ Sáu",
            5: "Thứ Bảy",
            6: "Chủ Nhật",
        }

        return weekdays[self.class_date.weekday()]

    @property
    def display_status(self):
        """Tự động xác định trạng thái theo ngày học."""

        if self.status == self.Status.CANCELLED:
            return "Đã hủy"

        if self.status == self.Status.COMPLETED:
            return "Đã hoàn thành"

        if self.class_date and self.class_date < timezone.localdate():
            return "Đã hoàn thành"

        return "Sắp diễn ra"

    def clean(self):

        if self.end_time <= self.start_time:
            raise ValidationError(
                {
                    "end_time":
                    "Giờ kết thúc phải lớn hơn giờ bắt đầu."
                }
            )

        if self.teacher and self.teacher.role != "teacher":
            raise ValidationError(
                {
                    "teacher":
                    "Người phụ trách phải có vai trò giảng viên."
                }
            )

        if self.class_group and self.teacher is None:
            self.teacher = self.class_group.teacher

        if self.delivery_mode == self.DeliveryMode.ONLINE:

            if not self.meeting_link:
                raise ValidationError(
                    {
                        "meeting_link":
                        "Lớp trực tuyến cần có liên kết học."
                    }
                )

        elif not self.location and not self.room:

            raise ValidationError(
                {
                    "location":
                    "Lớp trực tiếp cần có địa điểm hoặc phòng học."
                }
            )


# ==========================================
# 4. LỘ TRÌNH ĐÀO TẠO
# ==========================================

class CourseRoadmap(models.Model):

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="roadmaps",
        verbose_name="khóa học",
    )

    title = models.CharField(
        max_length=200,
        verbose_name="tên giai đoạn",
    )

    # ======================================
    # LỘ TRÌNH CƠ BẢN - CÔNG KHAI
    # ======================================

    description = models.TextField(
        blank=True,
        verbose_name="nội dung đào tạo cơ bản",
        help_text=(
            "Nội dung giới thiệu công khai. "
            "Khách truy cập và học viên chưa thanh toán "
            "đều có thể xem."
        ),
    )

    # ======================================
    # LỘ TRÌNH CHI TIẾT - CÓ PHÂN QUYỀN
    # ======================================

    detailed_content = models.TextField(
        blank=True,
        verbose_name="nội dung đào tạo chi tiết",
        help_text=(
            "Nội dung chuyên sâu dành cho học viên "
            "đã thanh toán thành công khóa học "
            "và người quản trị."
        ),
    )

    order = models.PositiveIntegerField(
        default=1,
        verbose_name="thứ tự",
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "giai đoạn đào tạo"
        verbose_name_plural = "lộ trình đào tạo"

    def __str__(self):
        return f"{self.course.title} - {self.title}"
