
from datetime import timedelta
import time
import traceback

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q

from apps.enrollments.models import Enrollment
from apps.notifications.models import Notification
from apps.payments.models import Payment

from .models import Schedule


# ==========================================
# CẤU HÌNH DEBUG
# ==========================================

DEBUG_SCHEDULE = True

# Tạm tắt email để kiểm tra nguyên nhân loading.
# Thông báo bên trong website vẫn hoạt động.
ENABLE_SCHEDULE_EMAILS = False


def schedule_debug(message):
    if DEBUG_SCHEDULE:
        print(
            f"[SCHEDULE DEBUG] {message}",
            flush=True,
        )


# ==========================================
# TÊN CÁC THỨ TRONG TUẦN
# ==========================================

WEEKDAY_LABELS = {
    0: "Thứ Hai",
    1: "Thứ Ba",
    2: "Thứ Tư",
    3: "Thứ Năm",
    4: "Thứ Sáu",
    5: "Thứ Bảy",
    6: "Chủ Nhật",
}


# ==========================================
# LỊCH HỌC ĐANG HOẠT ĐỘNG
# ==========================================

def _active_schedule_queryset(class_date):

    return Schedule.objects.filter(
        class_date=class_date,
    ).exclude(
        status=Schedule.Status.CANCELLED,
    )


# ==========================================
# KIỂM TRA TRÙNG LỊCH HỌC
# ==========================================

def find_conflicts(
    *,
    class_group,
    teacher,
    class_date,
    start_time,
    end_time,
    delivery_mode,
    location,
    room,
    exclude_schedule_id=None,
):

    if end_time <= start_time:
        raise ValidationError(
            "Giờ kết thúc phải lớn hơn giờ bắt đầu."
        )

    qs = _active_schedule_queryset(
        class_date
    ).filter(
        start_time__lt=end_time,
        end_time__gt=start_time,
    )

    if exclude_schedule_id:
        qs = qs.exclude(
            id=exclude_schedule_id
        )

    conflicts = []

    # --------------------------------------
    # KIỂM TRA GIẢNG VIÊN TRÙNG GIỜ
    # --------------------------------------

    if teacher:

        teacher_conflicts = qs.filter(
            teacher=teacher
        )

        for item in teacher_conflicts.select_related(
            "class_group",
            "teacher",
        ):

            conflicts.append(
                {
                    "type": "teacher",
                    "message": (
                        f"Giảng viên "
                        f"{teacher.get_full_name() or teacher.username} "
                        f"đang bận ở lớp {item.class_group.name} "
                        f"({item.start_time.strftime('%H:%M')}-"
                        f"{item.end_time.strftime('%H:%M')})."
                    ),
                    "schedule": item,
                }
            )

    # --------------------------------------
    # KIỂM TRA LỚP TRÙNG GIỜ
    # --------------------------------------

    class_conflicts = qs.filter(
        class_group=class_group
    )

    for item in class_conflicts.select_related(
        "class_group"
    ):

        conflicts.append(
            {
                "type": "class_group",
                "message": (
                    f"Lớp {class_group.name} "
                    f"đã có buổi học trùng giờ "
                    f"({item.start_time.strftime('%H:%M')}-"
                    f"{item.end_time.strftime('%H:%M')})."
                ),
                "schedule": item,
            }
        )

    # --------------------------------------
    # KIỂM TRA TRÙNG PHÒNG HỌC
    # --------------------------------------

    location_value = (
        location or room or ""
    ).strip()

    if (
        delivery_mode == Schedule.DeliveryMode.OFFLINE
        and location_value
    ):

        room_conflicts = qs.filter(
            delivery_mode=Schedule.DeliveryMode.OFFLINE,
        ).filter(
            Q(location__iexact=location_value)
            | Q(room__iexact=location_value)
        )

        for item in room_conflicts.select_related(
            "class_group"
        ):

            conflicts.append(
                {
                    "type": "room",
                    "message": (
                        f"Phòng/địa điểm {location_value} "
                        f"đang được dùng bởi lớp "
                        f"{item.class_group.name} "
                        f"({item.start_time.strftime('%H:%M')}-"
                        f"{item.end_time.strftime('%H:%M')})."
                    ),
                    "schedule": item,
                }
            )

    return conflicts


# ==========================================
# LẤY DANH SÁCH HỌC VIÊN ĐỦ ĐIỀU KIỆN
# ==========================================

def _eligible_student_ids(class_group):

    student_ids = (
        Enrollment.objects.filter(
            class_group=class_group,
        )
        .filter(
            Q(payment__status=Payment.Status.PAID)
            | Q(course__price=0)
        )
        .values_list(
            "student_id",
            flat=True,
        )
        .distinct()
    )

    return list(student_ids)


# ==========================================
# GỬI EMAIL TÙY CHỌN
# ==========================================

def _send_optional_emails(
    recipients,
    title,
    message,
):

    if not ENABLE_SCHEDULE_EMAILS:

        schedule_debug(
            "Đã bỏ qua gửi email SMTP."
        )

        return

    if not getattr(settings, "EMAIL_HOST", ""):
        return

    for user in recipients:

        if not user.email:
            continue

        send_mail(
            subject=title,
            message=message,
            from_email=getattr(
                settings,
                "DEFAULT_FROM_EMAIL",
                None,
            ),
            recipient_list=[user.email],
            fail_silently=True,
        )


# ==========================================
# TẠO THÔNG BÁO LỊCH HỌC
# ==========================================

def create_schedule_notifications(
    *,
    schedule,
    actor,
    action_label,
    detail_message,
):

    schedule_debug(
        f"Bắt đầu tạo thông báo lịch ID={schedule.id}"
    )

    started = time.monotonic()

    teacher_id = schedule.teacher_id

    schedule_debug(
        "Đang lấy danh sách học viên..."
    )

    student_ids = _eligible_student_ids(
        schedule.class_group
    )

    schedule_debug(
        f"Tìm thấy {len(student_ids)} học viên đủ điều kiện."
    )

    recipient_ids = set(student_ids)

    if teacher_id:
        recipient_ids.add(teacher_id)

    if not recipient_ids:

        schedule_debug(
            "Không có người nhận thông báo."
        )

        return

    # --------------------------------------
    # NỘI DUNG THÔNG BÁO
    # --------------------------------------

    date_text = (
        schedule.class_date.strftime("%d/%m/%Y")
        if schedule.class_date
        else "Chưa cập nhật"
    )

    time_text = (
        f"{schedule.start_time.strftime('%H:%M')} - "
        f"{schedule.end_time.strftime('%H:%M')}"
    )

    title = (
        f"Lịch học lớp {schedule.class_group.name}"
    )

    message = (
        f"{action_label}: {schedule.title}\n"
        f"Khóa học: {schedule.class_group.course.title}\n"
        f"Lớp: {schedule.class_group.name}\n"
        f"Ngày: {date_text}\n"
        f"Giờ: {time_text}\n"
        f"Chi tiết: {detail_message}"
    )

    # --------------------------------------
    # LẤY NGƯỜI NHẬN
    # --------------------------------------

    schedule_debug(
        "Đang truy vấn tài khoản người nhận..."
    )

    recipients = list(
        actor.__class__.objects.filter(
            id__in=recipient_ids
        )
    )

    # --------------------------------------
    # KIỂM TRA THÔNG BÁO ĐÃ TỒN TẠI
    # --------------------------------------

    schedule_debug(
        "Đang kiểm tra thông báo trùng..."
    )

    existing = set(
        Notification.objects.filter(
            recipient_id__in=recipient_ids,
            class_group=schedule.class_group,
            title=title,
            message=message,
        ).values_list(
            "recipient_id",
            flat=True,
        )
    )

    # --------------------------------------
    # TẠO THÔNG BÁO MỚI
    # --------------------------------------

    to_create = [
        Notification(
            recipient_id=user.id,
            sender=actor,
            class_group=schedule.class_group,
            title=title,
            message=message,
        )
        for user in recipients
        if user.id not in existing
    ]

    schedule_debug(
        f"Số thông báo cần tạo: {len(to_create)}"
    )

    if to_create:

        schedule_debug(
            "Bắt đầu bulk_create thông báo..."
        )

        Notification.objects.bulk_create(
            to_create
        )

        schedule_debug(
            "Đã lưu thông báo vào database."
        )

        # Email được tắt tạm thời để tránh
        # chờ SMTP trong request tạo lịch.
        _send_optional_emails(
            recipients,
            title,
            message,
        )

    elapsed = time.monotonic() - started

    schedule_debug(
        f"Hoàn thành thông báo sau {elapsed:.2f} giây."
    )


# ==========================================
# SINH NGÀY HỌC ĐỊNH KỲ
# ==========================================

def generate_recurring_dates(
    start_date,
    end_date,
    weekdays,
):

    if end_date < start_date:

        raise ValidationError(
            "Ngày kết thúc phải lớn hơn "
            "hoặc bằng ngày bắt đầu."
        )

    if not weekdays:

        raise ValidationError(
            "Vui lòng chọn ít nhất một thứ trong tuần."
        )

    try:
        weekday_set = {
            int(item)
            for item in weekdays
        }
    except (TypeError, ValueError):
        raise ValidationError(
            "Danh sách thứ học không hợp lệ."
        )

    if not weekday_set.issubset(set(range(7))):

        raise ValidationError(
            "Thứ học phải nằm trong khoảng từ 0 đến 6."
        )

    result = []

    current = start_date

    schedule_debug(
        f"Sinh lịch từ {start_date} đến {end_date}"
    )

    while current <= end_date:

        if current.weekday() in weekday_set:

            result.append(current)

        # Bắt buộc tăng ngày để vòng lặp kết thúc.
        current += timedelta(days=1)

    schedule_debug(
        f"Đã sinh {len(result)} ngày học."
    )

    return result


# ==========================================
# TẠO LỊCH HỌC ĐỊNH KỲ
# ==========================================

def create_recurring_schedules(
    *,
    class_group,
    teacher,
    start_date,
    end_date,
    weekdays,
    start_time,
    end_time,
    delivery_mode,
    location,
    meeting_link,
    title,
    content,
    note,
    actor,
):

    started = time.monotonic()

    schedule_debug(
        "===================================="
    )

    schedule_debug(
        "BẮT ĐẦU TẠO LỊCH HỌC ĐỊNH KỲ"
    )

    schedule_debug(
        f"Lớp ID: {class_group.pk}"
    )

    schedule_debug(
        f"Giảng viên ID: {teacher.pk if teacher else None}"
    )

    schedule_debug(
        f"Khoảng ngày: {start_date} -> {end_date}"
    )

    schedule_debug(
        f"Thứ học: {weekdays}"
    )

    # --------------------------------------
    # KIỂM TRA GIỜ HỌC
    # --------------------------------------

    if end_time <= start_time:

        raise ValidationError(
            "Giờ kết thúc phải lớn hơn giờ bắt đầu."
        )

    # --------------------------------------
    # SINH DANH SÁCH NGÀY HỌC
    # --------------------------------------

    schedule_debug(
        "SERVICE DEBUG 1: Bắt đầu sinh ngày học"
    )

    dates = generate_recurring_dates(
        start_date,
        end_date,
        weekdays,
    )

    if not dates:

        raise ValidationError(
            "Không có buổi học nào "
            "trong khoảng thời gian đã chọn."
        )

    schedule_debug(
        f"SERVICE DEBUG 2: Có {len(dates)} buổi học"
    )

    # --------------------------------------
    # KIỂM TRA TRÙNG LỊCH
    # --------------------------------------

    all_conflicts = []

    schedule_debug(
        "SERVICE DEBUG 3: Bắt đầu kiểm tra trùng lịch"
    )

    for index, class_date in enumerate(
        dates,
        start=1,
    ):

        schedule_debug(
            f"Kiểm tra trùng lịch {index}/{len(dates)}: "
            f"{class_date}"
        )

        conflicts = find_conflicts(
            class_group=class_group,
            teacher=teacher,
            class_date=class_date,
            start_time=start_time,
            end_time=end_time,
            delivery_mode=delivery_mode,
            location=location,
            room=location,
        )

        if conflicts:

            all_conflicts.append(
                {
                    "date": class_date,
                    "conflicts": conflicts,
                }
            )

    schedule_debug(
        "SERVICE DEBUG 4: Đã kiểm tra xong trùng lịch"
    )

    if all_conflicts:

        lines = []

        for item in all_conflicts:

            date_label = item["date"].strftime(
                "%d/%m/%Y"
            )

            reasons = "; ".join(
                conflict["message"]
                for conflict in item["conflicts"]
            )

            lines.append(
                f"- {date_label}: {reasons}"
            )

        raise ValidationError(
            "\n".join(lines)
        )

    # --------------------------------------
    # TẠO LỊCH VÀ THÔNG BÁO
    # --------------------------------------

    created = []

    schedule_debug(
        "SERVICE DEBUG 5: Bắt đầu transaction.atomic()"
    )

    try:

        with transaction.atomic():

            # Chỉ cập nhật giảng viên sau khi
            # đã kiểm tra xung đột lịch.
            if (
                class_group
                and teacher
                and not class_group.teacher_id
            ):

                schedule_debug(
                    "Đang phân công giảng viên cho lớp..."
                )

                class_group.teacher = teacher

                class_group.save(
                    update_fields=["teacher"]
                )

            for index, class_date in enumerate(
                dates,
                start=1,
            ):

                schedule_debug(
                    "------------------------------------"
                )

                schedule_debug(
                    f"SERVICE DEBUG 6: "
                    f"Đang tạo buổi {index}/{len(dates)} "
                    f"- {class_date}"
                )

                schedule = Schedule(
                    class_group=class_group,
                    teacher=teacher,
                    class_date=class_date,
                    day_of_week=WEEKDAY_LABELS[
                        class_date.weekday()
                    ],
                    start_time=start_time,
                    end_time=end_time,
                    delivery_mode=delivery_mode,
                    room=location,
                    location=location,
                    meeting_link=meeting_link,
                    title=title,
                    content=content,
                    note=note,
                )

                # --------------------------
                # KIỂM TRA MODEL
                # --------------------------

                schedule_debug(
                    "SERVICE DEBUG 7: "
                    "Bắt đầu schedule.full_clean()"
                )

                schedule.full_clean()

                schedule_debug(
                    "SERVICE DEBUG 8: "
                    "Hoàn thành schedule.full_clean()"
                )

                # --------------------------
                # LƯU LỊCH HỌC
                # --------------------------

                schedule_debug(
                    "SERVICE DEBUG 9: "
                    "Bắt đầu schedule.save()"
                )

                schedule.save()

                schedule_debug(
                    f"SERVICE DEBUG 10: "
                    f"Đã lưu lịch ID={schedule.pk}"
                )

                # --------------------------
                # TẠO THÔNG BÁO
                # --------------------------

                schedule_debug(
                    "SERVICE DEBUG 11: "
                    "Bắt đầu tạo thông báo"
                )

                create_schedule_notifications(
                    schedule=schedule,
                    actor=actor,
                    action_label="Tạo lịch học",
                    detail_message=(
                        "Admin đã tạo lịch học mới."
                    ),
                )

                schedule_debug(
                    "SERVICE DEBUG 12: "
                    "Hoàn thành tạo thông báo"
                )

                created.append(schedule)

        schedule_debug(
            "SERVICE DEBUG 13: "
            "Transaction đã commit thành công"
        )

    except Exception:

        schedule_debug(
            "SERVICE ERROR: Có lỗi trong quá trình tạo lịch"
        )

        traceback.print_exc()

        raise

    elapsed = time.monotonic() - started

    schedule_debug(
        f"SERVICE DEBUG 14: Hoàn thành "
        f"{len(created)} buổi sau {elapsed:.2f} giây"
    )

    return created
