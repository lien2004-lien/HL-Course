from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Count, F, Q

from apps.accounts.models import User
from apps.payments.models import Payment

from .models import CourseClass, Schedule
from .schedule_services import (
    WEEKDAY_LABELS,
    find_conflicts,
    validate_class_open,
)


# ==========================================================
# 1. LẤY DANH SÁCH LỚP ĐÃ ĐỦ ĐIỀU KIỆN MỞ
# ==========================================================

def get_open_classes():

    return (
        CourseClass.objects
        .filter(is_active=True)
        .annotate(
            paid_student_count=Count(
                "enrollments",
                filter=Q(
                    enrollments__payment__status=Payment.Status.PAID
                ),
                distinct=True,
            )
        )
        .filter(
            paid_student_count__gte=F("min_students")
        )
        .select_related(
            "course",
            "teacher",
        )
        .order_by(
            "course__title",
            "name",
            "id",
        )
    )


# ==========================================================
# 2. FORM TẠO VÀ CHỈNH SỬA BUỔI HỌC
# ==========================================================

class ScheduleForm(forms.ModelForm):

    class Meta:

        model = Schedule

        fields = [
            "class_group",
            "teacher",
            "class_date",
            "start_time",
            "end_time",
            "delivery_mode",
            "location",
            "meeting_link",
            "title",
            "content",
            "note",
            "status",
        ]

        widgets = {
            "class_date": forms.DateInput(
                attrs={"type": "date"}
            ),

            "start_time": forms.TimeInput(
                attrs={"type": "time"}
            ),

            "end_time": forms.TimeInput(
                attrs={"type": "time"}
            ),

            "content": forms.Textarea(
                attrs={"rows": 3}
            ),

            "note": forms.Textarea(
                attrs={"rows": 2}
            ),
        }

    # ======================================================
    # 2.1. KHỞI TẠO FORM
    # ======================================================

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # Lưu ID lớp ban đầu khi chỉnh sửa lịch cũ.

        self.original_class_id = (
            self.instance.class_group_id
            if self.instance and self.instance.pk
            else None
        )

        # Lấy danh sách ID của các lớp đã mở.

        allowed_ids = (
            get_open_classes()
            .order_by()
            .values_list("id", flat=True)
        )

        # ==================================================
        # DANH SÁCH LỚP ĐƯỢC PHÉP CHỌN
        # ==================================================

        if self.original_class_id:

            # Khi sửa lịch cũ, cho phép giữ nguyên
            # lớp hiện tại kể cả khi lớp chưa đủ
            # sĩ số hoặc đã bị đóng.

            class_queryset = CourseClass.objects.filter(
                Q(id__in=allowed_ids)
                |
                Q(id=self.original_class_id)
            )

        else:

            # Khi tạo lịch mới, chỉ cho phép
            # chọn những lớp đã đủ sĩ số.

            class_queryset = CourseClass.objects.filter(
                id__in=allowed_ids
            )

        self.fields["class_group"].queryset = (
            class_queryset
            .select_related(
                "course",
                "teacher",
            )
            .order_by(
                "course__title",
                "name",
                "id",
            )
        )

        self.fields["class_group"].help_text = (
            "Chỉ được tạo lịch học mới cho lớp "
            "đã đủ sĩ số tối thiểu."
        )

        self.fields["class_group"].error_messages[
            "invalid_choice"
        ] = (
            "Lớp học không hợp lệ, đã đóng "
            "hoặc chưa đủ sĩ số tối thiểu."
        )

        # ==================================================
        # DANH SÁCH GIẢNG VIÊN
        # ==================================================

        self.fields["teacher"].queryset = (
            User.objects
            .filter(
                role=User.Role.TEACHER,
                is_active=True,
            )
            .order_by("username")
        )

        self.fields["teacher"].required = False

    # ======================================================
    # 2.2. KIỂM TRA DỮ LIỆU FORM
    # ======================================================

    def clean(self):

        cleaned_data = super().clean()

        class_group = cleaned_data.get(
            "class_group"
        )

        teacher = (
            cleaned_data.get("teacher")
            or (
                class_group.teacher
                if class_group
                else None
            )
        )

        class_date = cleaned_data.get(
            "class_date"
        )

        start_time = cleaned_data.get(
            "start_time"
        )

        end_time = cleaned_data.get(
            "end_time"
        )

        delivery_mode = cleaned_data.get(
            "delivery_mode"
        )

        location = cleaned_data.get(
            "location"
        )

        meeting_link = cleaned_data.get(
            "meeting_link"
        )

        status = cleaned_data.get(
            "status"
        )

        # ==================================================
        # 2.3. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
        # ==================================================

        if class_group:

            # Kiểm tra khi tạo lịch mới hoặc
            # chuyển lịch cũ sang lớp khác.
            #
            # Nếu chỉ chỉnh sửa lịch cũ và giữ
            # nguyên lớp thì vẫn cho phép Admin
            # quản lý dữ liệu.

            is_new_schedule = (
                not self.instance.pk
            )

            is_changed_class = (
                class_group.pk
                != self.original_class_id
            )

            if is_new_schedule or is_changed_class:

                try:

                    validate_class_open(
                        class_group
                    )

                except ValidationError as exc:

                    self.add_error(
                        "class_group",
                        " ".join(exc.messages),
                    )

        # ==================================================
        # 2.4. KIỂM TRA GIẢNG VIÊN
        # ==================================================

        if teacher:

            if teacher.role != User.Role.TEACHER:

                self.add_error(
                    "teacher",
                    (
                        "Người phụ trách phải là "
                        "giảng viên hợp lệ."
                    ),
                )

            elif not teacher.is_active:

                self.add_error(
                    "teacher",
                    (
                        "Giảng viên đã ngừng "
                        "hoạt động."
                    ),
                )

        # Kiểm tra giảng viên có khớp với
        # giảng viên phụ trách lớp hay không.

        if (
            class_group
            and teacher
            and class_group.teacher_id
            and class_group.teacher_id != teacher.id
        ):

            self.add_error(
                "teacher",
                (
                    "Giảng viên không khớp với "
                    "lớp học đã phân công."
                ),
            )

        # ==================================================
        # 2.5. KIỂM TRA NGÀY VÀ GIỜ HỌC
        # ==================================================

        if not class_date:

            if "class_date" not in self.errors:

                self.add_error(
                    "class_date",
                    "Vui lòng chọn ngày học.",
                )

        if (
            start_time
            and end_time
            and end_time <= start_time
        ):

            self.add_error(
                "end_time",
                (
                    "Giờ kết thúc phải lớn hơn "
                    "giờ bắt đầu."
                ),
            )

        # ==================================================
        # 2.6. KIỂM TRA HÌNH THỨC HỌC
        # ==================================================

        if (
            delivery_mode == Schedule.DeliveryMode.ONLINE
            and not meeting_link
        ):

            if "meeting_link" not in self.errors:

                self.add_error(
                    "meeting_link",
                    (
                        "Lớp trực tuyến cần có "
                        "liên kết học."
                    ),
                )

        if (
            delivery_mode == Schedule.DeliveryMode.OFFLINE
            and not location
            and not getattr(self.instance, "room", "")
        ):

            if "location" not in self.errors:

                self.add_error(
                    "location",
                    (
                        "Lớp trực tiếp cần có "
                        "phòng học hoặc địa điểm."
                    ),
                )

        # ==================================================
        # 2.7. KIỂM TRA TRÙNG LỊCH HỌC
        # ==================================================

        # Không kiểm tra trùng lịch khi buổi học
        # đang được chuyển sang trạng thái đã hủy.
        #
        # Vẫn kiểm tra trùng lớp và phòng học
        # kể cả khi chưa có giảng viên.

        if (
            class_group
            and class_date
            and start_time
            and end_time
            and status != Schedule.Status.CANCELLED
            and not self.errors
        ):

            conflicts = find_conflicts(

                class_group=class_group,

                teacher=teacher,

                class_date=class_date,

                start_time=start_time,

                end_time=end_time,

                delivery_mode=delivery_mode,

                location=location,

                room=(
                    location
                    or getattr(
                        self.instance,
                        "room",
                        "",
                    )
                ),

                exclude_schedule_id=(
                    self.instance.pk
                    if self.instance
                    and self.instance.pk
                    else None
                ),
            )

            if conflicts:

                raise ValidationError(
                    "\n".join(
                        item["message"]
                        for item in conflicts
                    )
                )

        # ==================================================
        # 2.8. TỰ ĐỘNG XÁC ĐỊNH THỨ TRONG TUẦN
        # ==================================================

        if class_date:

            cleaned_data["day_of_week"] = (
                WEEKDAY_LABELS.get(
                    class_date.weekday(),
                    "",
                )
            )

        return cleaned_data


# ==========================================================
# 3. FORM TẠO LỊCH HỌC ĐỊNH KỲ
# ==========================================================

class RecurringScheduleForm(forms.Form):

    # ======================================================
    # 3.1. THÔNG TIN LỚP VÀ GIẢNG VIÊN
    # ======================================================

    class_group = forms.ModelChoiceField(

        queryset=CourseClass.objects.none(),

        label="Lớp học",

        help_text=(
            "Chỉ hiển thị những lớp đã đủ "
            "sĩ số tối thiểu và chưa bị đóng."
        ),

        error_messages={
            "invalid_choice": (
                "Lớp học không hợp lệ, đã đóng "
                "hoặc chưa đủ sĩ số tối thiểu."
            ),
        },
    )

    teacher = forms.ModelChoiceField(

        queryset=User.objects.filter(
            role=User.Role.TEACHER,
            is_active=True,
        ).order_by("username"),

        label="Giảng viên phụ trách",
    )

    # ======================================================
    # 3.2. KHOẢNG THỜI GIAN HỌC
    # ======================================================

    start_date = forms.DateField(

        label="Ngày bắt đầu",

        widget=forms.DateInput(
            attrs={"type": "date"}
        ),
    )

    end_date = forms.DateField(

        label="Ngày kết thúc",

        widget=forms.DateInput(
            attrs={"type": "date"}
        ),
    )

    weekdays = forms.MultipleChoiceField(

        label="Thứ trong tuần",

        choices=[
            (str(key), value)
            for key, value in WEEKDAY_LABELS.items()
        ],

        widget=forms.CheckboxSelectMultiple,
    )

    start_time = forms.TimeField(

        label="Giờ bắt đầu",

        widget=forms.TimeInput(
            attrs={"type": "time"}
        ),
    )

    end_time = forms.TimeField(

        label="Giờ kết thúc",

        widget=forms.TimeInput(
            attrs={"type": "time"}
        ),
    )

    # ======================================================
    # 3.3. HÌNH THỨC VÀ ĐỊA ĐIỂM HỌC
    # ======================================================

    delivery_mode = forms.ChoiceField(

        label="Hình thức học",

        choices=Schedule.DeliveryMode.choices,

        initial=Schedule.DeliveryMode.OFFLINE,
    )

    location = forms.CharField(

        label="Phòng học / địa điểm",

        required=False,

        max_length=255,
    )

    meeting_link = forms.URLField(

        label="Google Meet / Zoom",

        required=False,
    )

    # ======================================================
    # 3.4. NỘI DUNG BUỔI HỌC
    # ======================================================

    title = forms.CharField(

        label="Tiêu đề buổi học",

        max_length=200,

        initial="Buổi học định kỳ",
    )

    content = forms.CharField(

        label="Nội dung buổi học",

        required=False,

        widget=forms.Textarea(
            attrs={"rows": 3}
        ),
    )

    note = forms.CharField(

        label="Ghi chú",

        required=False,

        widget=forms.Textarea(
            attrs={"rows": 2}
        ),
    )

    # ======================================================
    # 3.5. KHỞI TẠO FORM
    # ======================================================

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # Lấy danh sách lớp đủ điều kiện mở
        # tại thời điểm khởi tạo form.

        self.fields["class_group"].queryset = (
            get_open_classes()
        )

    # ======================================================
    # 3.6. KIỂM TRA DỮ LIỆU FORM
    # ======================================================

    def clean(self):

        cleaned_data = super().clean()

        class_group = cleaned_data.get(
            "class_group"
        )

        teacher = cleaned_data.get(
            "teacher"
        )

        start_date = cleaned_data.get(
            "start_date"
        )

        end_date = cleaned_data.get(
            "end_date"
        )

        start_time = cleaned_data.get(
            "start_time"
        )

        end_time = cleaned_data.get(
            "end_time"
        )

        delivery_mode = cleaned_data.get(
            "delivery_mode"
        )

        location = cleaned_data.get(
            "location"
        )

        meeting_link = cleaned_data.get(
            "meeting_link"
        )

        # ==================================================
        # 3.7. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
        # ==================================================

        if class_group:

            try:

                validate_class_open(
                    class_group
                )

            except ValidationError as exc:

                self.add_error(
                    "class_group",
                    " ".join(exc.messages),
                )

        # ==================================================
        # 3.8. KIỂM TRA GIẢNG VIÊN
        # ==================================================

        if (
            class_group
            and teacher
            and class_group.teacher_id
            and class_group.teacher_id != teacher.id
        ):

            self.add_error(
                "teacher",
                (
                    "Giảng viên không khớp với "
                    "lớp học đã phân công."
                ),
            )

        # ==================================================
        # 3.9. KIỂM TRA KHOẢNG NGÀY
        # ==================================================

        if (
            start_date
            and end_date
            and end_date < start_date
        ):

            self.add_error(
                "end_date",
                (
                    "Ngày kết thúc phải lớn hơn "
                    "hoặc bằng ngày bắt đầu."
                ),
            )

        # ==================================================
        # 3.10. KIỂM TRA GIỜ HỌC
        # ==================================================

        if (
            start_time
            and end_time
            and end_time <= start_time
        ):

            self.add_error(
                "end_time",
                (
                    "Giờ kết thúc phải lớn hơn "
                    "giờ bắt đầu."
                ),
            )

        # ==================================================
        # 3.11. KIỂM TRA LỚP HỌC TRỰC TUYẾN
        # ==================================================

        if (
            delivery_mode == Schedule.DeliveryMode.ONLINE
            and not meeting_link
        ):

            if "meeting_link" not in self.errors:

                self.add_error(
                    "meeting_link",
                    (
                        "Lớp trực tuyến cần có "
                        "liên kết học."
                    ),
                )

        # ==================================================
        # 3.12. KIỂM TRA LỚP HỌC TRỰC TIẾP
        # ==================================================

        if (
            delivery_mode == Schedule.DeliveryMode.OFFLINE
            and not location
        ):

            if "location" not in self.errors:

                self.add_error(
                    "location",
                    (
                        "Lớp trực tiếp cần có "
                        "phòng học hoặc địa điểm."
                    ),
                )

        return cleaned_data