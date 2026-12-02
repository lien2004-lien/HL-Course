from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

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

    # True: lớp chưa bị đóng, vẫn được tiếp nhận học viên.
    # Không đồng nghĩa với việc lớp đã đủ sĩ số mở lớp.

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

    # ==========================================
    # KIỂM TRA SĨ SỐ HỢP LỆ
    # ==========================================

    def clean(self):
        super().clean()

        errors = {}

        if self.min_students is not None:
            if self.min_students < 1:
                errors["min_students"] = (
                    "Sĩ số tối thiểu phải lớn hơn 0."
                )

        if self.max_students is not None:
            if self.max_students < 1:
                errors["max_students"] = (
                    "Sĩ số tối đa phải lớn hơn 0."
                )

        if (
            self.min_students is not None
            and self.max_students is not None
            and self.min_students > self.max_students
        ):
            errors["max_students"] = (
                "Sĩ số tối đa không được nhỏ hơn "
                "sĩ số tối thiểu."
            )

        if errors:
            raise ValidationError(errors)

    # ==========================================
    # ĐẾM HỌC VIÊN ĐÃ THANH TOÁN
    # ==========================================

    @property
    def student_count(self):

        if not self.pk:
            return 0

        return self.enrollments.filter(
            payment__status="paid"
        ).count()

    # ==========================================
    # KIỂM TRA LỚP ĐÃ ĐẦY
    # ==========================================

    @property
    def is_full(self):
        return self.student_count >= self.max_students

    # ==========================================
    # KIỂM TRA ĐỦ SĨ SỐ TỐI THIỂU
    # ==========================================

    @property
    def has_minimum_students(self):
        return self.student_count >= self.min_students

    # ==========================================
    # KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ==========================================

    @property
    def is_open(self):

        return (
            self.is_active
            and self.has_minimum_students
        )

    # ==========================================
    # KIỂM TRA LỚP ĐANG CHỜ ĐỦ SĨ SỐ
    # ==========================================

    @property
    def is_waiting(self):

        return (
            self.is_active
            and not self.has_minimum_students
        )

    # ==========================================
    # SỐ HỌC VIÊN CẦN THÊM ĐỂ MỞ LỚP
    # ==========================================

    @property
    def students_needed(self):

        return max(
            0,
            self.min_students - self.student_count
        )

    # ==========================================
    # SỐ CHỖ TRỐNG CÒN LẠI
    # ==========================================

    @property
    def remaining_slots(self):

        return max(
            0,
            self.max_students - self.student_count
        )

    # ==========================================
    # KIỂM TRA CÓ THỂ TIẾP NHẬN HỌC VIÊN
    # ==========================================

    @property
    def can_accept_students(self):

        return (
            self.is_active
            and not self.is_full
        )

    # ==========================================
    # TRẠNG THÁI LỚP HỌC
    # ==========================================

    @property
    def display_status(self):

        if not self.is_active:
            return "Đã đóng lớp"

        student_count = self.student_count

        if student_count < self.min_students:
            return "Chờ đủ sĩ số"

        if student_count >= self.max_students:
            return "Đã đủ sĩ số tối đa"

        return "Đang hoạt động"

    # ==========================================
    # DANH SÁCH HỌC VIÊN ĐÃ THANH TOÁN
    # ==========================================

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

        ordering = [
            "class_date",
            "start_time",
            "id",
        ]

        indexes = [
            models.Index(
                fields=["class_group", "class_date"]
            ),
            models.Index(
                fields=["teacher", "class_date"]
            ),
            models.Index(
                fields=["status", "class_date"]
            ),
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

    # ==========================================
    # HIỂN THỊ THỨ TRONG TUẦN
    # ==========================================

    @property
    def display_weekday(self):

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

    # ==========================================
    # HIỂN THỊ TRẠNG THÁI BUỔI HỌC
    # ==========================================

    @property
    def display_status(self):

        if self.status == self.Status.CANCELLED:
            return "Đã hủy"

        if self.status == self.Status.COMPLETED:
            return "Đã hoàn thành"

        if (
            self.class_date
            and self.class_date < timezone.localdate()
        ):
            return "Đã hoàn thành"

        return "Sắp diễn ra"

    # ==========================================
    # KIỂM TRA DỮ LIỆU LỊCH HỌC
    # ==========================================

    def clean(self):

        super().clean()

        # --------------------------------------
        # KIỂM TRA ĐIỀU KIỆN MỞ LỚP
        # --------------------------------------

        # Chỉ kiểm tra khi tạo lịch mới hoặc
        # chuyển lịch sang một lớp khác.
        # Không khóa việc chỉnh sửa, hủy lịch cũ.

        if self.class_group_id:

            is_new_schedule = self._state.adding
            changed_class = False

            if not is_new_schedule and self.pk:

                old_class_id = (
                    Schedule.objects
                    .filter(pk=self.pk)
                    .values_list(
                        "class_group_id",
                        flat=True,
                    )
                    .first()
                )

                changed_class = (
                    old_class_id != self.class_group_id
                )

            if is_new_schedule or changed_class:

                lop_hoc = self.class_group

                if not lop_hoc.is_active:

                    raise ValidationError({
                        "class_group":
                        "Lớp học đã đóng, "
                        "không thể tạo lịch học."
                    })

                student_count = lop_hoc.student_count

                if student_count < lop_hoc.min_students:

                    raise ValidationError({
                        "class_group": (
                            f"Lớp hiện có {student_count}/"
                            f"{lop_hoc.min_students} "
                            "học viên đã thanh toán. "
                            "Chưa đủ sĩ số để mở lớp "
                            "và tạo lịch học."
                        )
                    })

        # --------------------------------------
        # KIỂM TRA THỜI GIAN
        # --------------------------------------

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time <= self.start_time
        ):

            raise ValidationError({
                "end_time":
                "Giờ kết thúc phải lớn hơn giờ bắt đầu."
            })

        # --------------------------------------
        # KIỂM TRA GIẢNG VIÊN
        # --------------------------------------

        if (
            self.teacher
            and self.teacher.role != "teacher"
        ):

            raise ValidationError({
                "teacher":
                "Người phụ trách phải có vai trò giảng viên."
            })

        if self.class_group_id and self.teacher is None:
            self.teacher = self.class_group.teacher

        # --------------------------------------
        # KIỂM TRA HÌNH THỨC HỌC
        # --------------------------------------

        if self.delivery_mode == self.DeliveryMode.ONLINE:

            if not self.meeting_link:

                raise ValidationError({
                    "meeting_link":
                    "Lớp trực tuyến cần có liên kết học."
                })

        elif not self.location and not self.room:

            raise ValidationError({
                "location":
                "Lớp trực tiếp cần có địa điểm hoặc phòng học."
            })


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