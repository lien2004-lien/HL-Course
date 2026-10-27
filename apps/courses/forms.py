from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.models import User

from .models import CourseClass, Schedule
from .schedule_services import WEEKDAY_LABELS, find_conflicts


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
            "class_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
            "content": forms.Textarea(attrs={"rows": 3}),
            "note": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["class_group"].queryset = CourseClass.objects.filter(is_active=True).select_related("course")
        self.fields["teacher"].queryset = User.objects.filter(role=User.Role.TEACHER, is_active=True)
        self.fields["teacher"].required = False

    def clean(self):
        cleaned_data = super().clean()

        class_group = cleaned_data.get("class_group")
        teacher = cleaned_data.get("teacher") or (class_group.teacher if class_group else None)
        class_date = cleaned_data.get("class_date")
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        delivery_mode = cleaned_data.get("delivery_mode")
        location = cleaned_data.get("location")

        if class_group and not class_group.is_active:
            self.add_error("class_group", "Lớp học không hợp lệ hoặc đã ngừng hoạt động.")

        if teacher and teacher.role != User.Role.TEACHER:
            self.add_error("teacher", "Người phụ trách phải là giảng viên hợp lệ.")

        if class_group and teacher and class_group.teacher_id and class_group.teacher_id != teacher.id:
            self.add_error("teacher", "Giảng viên không khớp với lớp học đã phân công.")

        if not class_date:
            self.add_error("class_date", "Vui lòng chọn ngày học.")

        if start_time and end_time and end_time <= start_time:
            self.add_error("end_time", "Giờ kết thúc phải lớn hơn giờ bắt đầu.")

        if (
            class_group
            and teacher
            and class_date
            and start_time
            and end_time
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
                room=location,
                exclude_schedule_id=self.instance.id if self.instance and self.instance.id else None,
            )
            if conflicts:
                raise ValidationError("\n".join(item["message"] for item in conflicts))

        if class_date:
            cleaned_data["day_of_week"] = WEEKDAY_LABELS.get(class_date.weekday(), "")

        return cleaned_data


class RecurringScheduleForm(forms.Form):
    class_group = forms.ModelChoiceField(
        queryset=CourseClass.objects.filter(is_active=True).select_related("course"),
        label="Lớp học",
    )
    teacher = forms.ModelChoiceField(
        queryset=User.objects.filter(role=User.Role.TEACHER, is_active=True),
        label="Giảng viên phụ trách",
    )
    start_date = forms.DateField(
        label="Ngày bắt đầu",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    end_date = forms.DateField(
        label="Ngày kết thúc",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    weekdays = forms.MultipleChoiceField(
        label="Thứ trong tuần",
        choices=[(str(key), value) for key, value in WEEKDAY_LABELS.items()],
        widget=forms.CheckboxSelectMultiple,
    )
    start_time = forms.TimeField(
        label="Giờ bắt đầu",
        widget=forms.TimeInput(attrs={"type": "time"}),
    )
    end_time = forms.TimeField(
        label="Giờ kết thúc",
        widget=forms.TimeInput(attrs={"type": "time"}),
    )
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
    title = forms.CharField(
        label="Tiêu đề buổi học",
        max_length=200,
        initial="Buổi học định kỳ",
    )
    content = forms.CharField(
        label="Nội dung buổi học",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    note = forms.CharField(
        label="Ghi chú",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    def clean(self):
        cleaned_data = super().clean()

        class_group = cleaned_data.get("class_group")
        teacher = cleaned_data.get("teacher")
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")
        delivery_mode = cleaned_data.get("delivery_mode")
        location = cleaned_data.get("location")
        meeting_link = cleaned_data.get("meeting_link")

        if class_group and teacher and class_group.teacher_id and class_group.teacher_id != teacher.id:
            self.add_error("teacher", "Giảng viên không khớp với lớp học đã phân công.")

        if start_date and end_date and end_date < start_date:
            self.add_error("end_date", "Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.")

        if start_time and end_time and end_time <= start_time:
            self.add_error("end_time", "Giờ kết thúc phải lớn hơn giờ bắt đầu.")

        if delivery_mode == Schedule.DeliveryMode.ONLINE and not meeting_link:
            self.add_error("meeting_link", "Lớp trực tuyến cần có liên kết học.")

        if delivery_mode == Schedule.DeliveryMode.OFFLINE and not location:
            self.add_error("location", "Lớp trực tiếp cần có phòng học hoặc địa điểm.")

        return cleaned_data
