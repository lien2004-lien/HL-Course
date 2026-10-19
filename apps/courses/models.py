
from django.db import models
from apps.accounts.models import User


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

    class_group = models.ForeignKey(
        CourseClass,
        on_delete=models.CASCADE,
        related_name="schedules",
        verbose_name="lớp học",
    )

    day_of_week = models.CharField(
        max_length=20,
        verbose_name="thứ trong tuần",
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    room = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="phòng học",
    )

    note = models.TextField(
        blank=True,
        verbose_name="ghi chú",
    )

    class Meta:
        verbose_name = "lịch học"
        verbose_name_plural = "lịch học"

    def __str__(self):
        return (
            f"{self.class_group} - "
            f"{self.day_of_week} "
            f"{self.start_time}-{self.end_time}"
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

    description = models.TextField(
        blank=True,
        verbose_name="nội dung đào tạo",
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
