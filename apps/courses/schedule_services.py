from datetime import timedelta
import re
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

from .models import Schedule, CourseClass, Course


# ==========================================================
# 1. CẤU HÌNH DEBUG
# ==========================================================

DEBUG_SCHEDULE = True

ENABLE_SCHEDULE_EMAILS = False


def schedule_debug(message):

    if DEBUG_SCHEDULE:

        print(
            f"[SCHEDULE DEBUG] {message}",
            flush=True,
        )


# ==========================================================
# 2. TÊN CÁC THỨ TRONG TUẦN
# ==========================================================

WEEKDAY_LABELS = {
    0: "Thứ Hai",
    1: "Thứ Ba",
    2: "Thứ Tư",
    3: "Thứ Năm",
    4: "Thứ Sáu",
    5: "Thứ Bảy",
    6: "Chủ Nhật",
}


# ==========================================================
# 3. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def validate_class_open(class_group):

    # Kiểm tra lớp đã bị đóng hay chưa.

    if not class_group.is_active:

        raise ValidationError(
            "Lớp học đã đóng. "
            "Không thể tạo lịch học."
        )

    # Lấy số học viên đã thanh toán thành công.

    student_count = class_group.student_count

    # Kiểm tra sĩ số tối thiểu.

    if student_count < class_group.min_students:

        students_needed = (
            class_group.min_students - student_count
        )

        raise ValidationError(
            f"Khóa học: {class_group.course.title}. "
            f"Lớp: {class_group.name}. "
            f"Hiện có {student_count}/"
            f"{class_group.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {students_needed} học viên "
            f"để đủ điều kiện mở lớp."
        )


# ==========================================================
# 4. TỰ ĐỘNG ĐÁNH SỐ BUỔI HỌC
# ==========================================================

def get_next_session_number(class_group):

    existing_titles = list(
        Schedule.objects.filter(
            class_group=class_group,
        ).values_list(
            "title",
            flat=True,
        )
    )

    max_number = 0

    for existing_title in existing_titles:

        match = re.match(
            r"^Buổi\s+(\d+)\b",
            (existing_title or "").strip(),
            flags=re.IGNORECASE,
        )

        if match:

            number = int(match.group(1))

            max_number = max(
                max_number,
                number,
            )

    return max(
        len(existing_titles),
        max_number,
    ) + 1


def build_session_title(session_number, title=""):

    original_title = (title or "").strip()

    default_titles = {
        "",
        "buổi học",
        "buổi học định kỳ",
        "buổi học mới",
    }

    if original_title.casefold() in default_titles:

        return f"Buổi {session_number}"

    # Loại bỏ số buổi cũ nếu tiêu đề
    # đã có dạng Buổi 1, Buổi 2...

    original_title = re.sub(
        r"^Buổi\s+\d+\b\s*[-–—:]?\s*",
        "",
        original_title,
        flags=re.IGNORECASE,
    ).strip()

    if not original_title:

        return f"Buổi {session_number}"

    return (
        f"Buổi {session_number} - {original_title}"
    )


# ==========================================================
# 5. LỊCH HỌC ĐANG HOẠT ĐỘNG
# ==========================================================

def _active_schedule_queryset(class_date):

    return Schedule.objects.filter(
        class_date=class_date,
    ).exclude(
        status=Schedule.Status.CANCELLED,
    )


# ==========================================================
# 6. KIỂM TRA TRÙNG LỊCH HỌC
# ==========================================================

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

    # Kiểm tra thời gian hợp lệ.

    if end_time <= start_time:

        raise ValidationError(
            "Giờ kết thúc phải lớn hơn giờ bắt đầu."
        )

    # Lấy các buổi học có thời gian giao nhau.

    qs = _active_schedule_queryset(
        class_date
    ).filter(
        start_time__lt=end_time,
        end_time__gt=start_time,
    )

    # Bỏ qua lịch hiện tại khi chỉnh sửa.

    if exclude_schedule_id:

        qs = qs.exclude(
            id=exclude_schedule_id
        )

    conflicts = []

    # ======================================================
    # 6.1. KIỂM TRA GIẢNG VIÊN TRÙNG GIỜ
    # ======================================================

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
                        f"đang bận ở lớp "
                        f"{item.class_group.name} "
                        f"({item.start_time.strftime('%H:%M')}-"
                        f"{item.end_time.strftime('%H:%M')})."
                    ),

                    "schedule": item,
                }
            )

    # ======================================================
    # 6.2. KIỂM TRA LỚP TRÙNG GIỜ
    # ======================================================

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

    # ======================================================
    # 6.3. KIỂM TRA TRÙNG PHÒNG HỌC
    # ======================================================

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


# ==========================================================
# 7. LẤY DANH SÁCH HỌC VIÊN ĐỦ ĐIỀU KIỆN
# ==========================================================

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


# ==========================================================
# 8. GỬI EMAIL TÙY CHỌN
# ==========================================================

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


# ==========================================================
# 9. TẠO THÔNG BÁO LỊCH HỌC
# ==========================================================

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

    # ======================================================
    # 9.1. LẤY DANH SÁCH HỌC VIÊN
    # ======================================================

    schedule_debug(
        "Đang lấy danh sách học viên..."
    )

    student_ids = _eligible_student_ids(
        schedule.class_group
    )

    schedule_debug(
        f"Tìm thấy {len(student_ids)} "
        f"học viên đủ điều kiện."
    )

    recipient_ids = set(student_ids)

    # Bổ sung giảng viên vào danh sách người nhận.

    if teacher_id:

        recipient_ids.add(teacher_id)

    if not recipient_ids:

        schedule_debug(
            "Không có người nhận thông báo."
        )

        return

    # ======================================================
    # 9.2. NỘI DUNG THÔNG BÁO
    # ======================================================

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

    # ======================================================
    # 9.3. LẤY NGƯỜI NHẬN
    # ======================================================

    schedule_debug(
        "Đang truy vấn tài khoản người nhận..."
    )

    recipients = list(
        actor.__class__.objects.filter(
            id__in=recipient_ids
        )
    )

    # ======================================================
    # 9.4. KIỂM TRA THÔNG BÁO ĐÃ TỒN TẠI
    # ======================================================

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

    # ======================================================
    # 9.5. TẠO THÔNG BÁO MỚI
    # ======================================================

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

        _send_optional_emails(
            recipients,
            title,
            message,
        )

    elapsed = time.monotonic() - started

    schedule_debug(
        f"Hoàn thành thông báo "
        f"sau {elapsed:.2f} giây."
    )


# ==========================================================
# 10. SINH NGÀY HỌC ĐỊNH KỲ
# ==========================================================

def generate_recurring_dates(
    start_date,
    end_date,
    weekdays,
):

    # ======================================================
    # 10.1. KIỂM TRA KHOẢNG NGÀY
    # ======================================================

    if end_date < start_date:

        raise ValidationError(
            "Ngày kết thúc phải lớn hơn "
            "hoặc bằng ngày bắt đầu."
        )

    # ======================================================
    # 10.2. KIỂM TRA THỨ HỌC
    # ======================================================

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

    # ======================================================
    # 10.3. SINH DANH SÁCH NGÀY HỌC
    # ======================================================

    result = []

    current = start_date

    schedule_debug(
        f"Sinh lịch từ {start_date} đến {end_date}"
    )

    while current <= end_date:

        if current.weekday() in weekday_set:

            result.append(current)

        current += timedelta(days=1)

    schedule_debug(
        f"Đã sinh {len(result)} ngày học."
    )

    return result


# ==========================================================
# 11. TẠO LỊCH HỌC ĐỊNH KỲ
# ==========================================================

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
        f"Giảng viên ID: "
        f"{teacher.pk if teacher else None}"
    )

    schedule_debug(
        f"Khoảng ngày: {start_date} -> {end_date}"
    )

    schedule_debug(
        f"Thứ học: {weekdays}"
    )

    # ======================================================
    # 11.1. KIỂM TRA GIỜ HỌC
    # ======================================================

    if end_time <= start_time:

        raise ValidationError(
            "Giờ kết thúc phải lớn hơn giờ bắt đầu."
        )

    # ======================================================
    # 11.2. SINH DANH SÁCH NGÀY HỌC
    # ======================================================

    schedule_debug(
        "Bắt đầu sinh ngày học."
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
        f"Đã sinh {len(dates)} ngày học."
    )

    # ======================================================
    # 11.3. TẠO LỊCH VÀ THÔNG BÁO
    # ======================================================

    created = []

    try:

        with transaction.atomic():

            # ==============================================
            # KHÓA KHÓA HỌC
            # ==============================================

            # Thống nhất thứ tự khóa với
            # thuật toán phân lớp tự động.

            course_id = class_group.course_id

            Course.objects.select_for_update().get(
                pk=course_id
            )

            # ==============================================
            # KHÓA VÀ ĐỌC LẠI LỚP HỌC
            # ==============================================

            class_group = (
                CourseClass.objects
                .select_for_update()
                .get(
                    pk=class_group.pk,
                    course_id=course_id,
                )
            )

            # ==============================================
            # KIỂM TRA ĐIỀU KIỆN MỞ LỚP
            # ==============================================

            # Lớp phải chưa bị đóng và có đủ
            # số học viên đã thanh toán tối thiểu.
            #
            # Nếu chưa đủ sĩ số thì dừng giao dịch,
            # không tạo lịch và không gửi thông báo.

            validate_class_open(class_group)

            schedule_debug(
                f"Lớp đủ điều kiện mở: "
                f"{class_group.student_count}/"
                f"{class_group.max_students} học viên."
            )

            # ==============================================
            # KIỂM TRA TRÙNG LỊCH
            # ==============================================

            all_conflicts = []

            schedule_debug(
                "Bắt đầu kiểm tra trùng lịch."
            )

            for index, class_date in enumerate(
                dates,
                start=1,
            ):

                schedule_debug(
                    f"Kiểm tra trùng lịch "
                    f"{index}/{len(dates)}: "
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
                "Đã kiểm tra xong trùng lịch."
            )

            # ==============================================
            # XỬ LÝ KHI CÓ LỊCH BỊ TRÙNG
            # ==============================================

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

            # ==============================================
            # PHÂN CÔNG GIẢNG VIÊN
            # ==============================================

            if (
                teacher
                and not class_group.teacher_id
            ):

                schedule_debug(
                    "Đang phân công giảng viên cho lớp."
                )

                class_group.teacher = teacher

                class_group.save(
                    update_fields=["teacher"]
                )

            # ==============================================
            # XÁC ĐỊNH SỐ BUỔI BẮT ĐẦU
            # ==============================================

            next_session_number = (
                get_next_session_number(
                    class_group
                )
            )

            schedule_debug(
                f"Bắt đầu đánh số từ buổi "
                f"{next_session_number}"
            )

            # ==============================================
            # TẠO TỪNG BUỔI HỌC
            # ==============================================

            for index, class_date in enumerate(
                dates,
                start=1,
            ):

                session_number = (
                    next_session_number
                    + index
                    - 1
                )

                session_title = build_session_title(
                    session_number,
                    title,
                )

                schedule_debug(
                    "------------------------------------"
                )

                schedule_debug(
                    f"Đang tạo {session_title} "
                    f"- {class_date}"
                )

                # ==========================================
                # KHỞI TẠO ĐỐI TƯỢNG LỊCH HỌC
                # ==========================================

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

                    # Tiêu đề tự động theo số buổi.

                    title=session_title,

                    content=content,

                    note=note,
                )

                # ==========================================
                # KIỂM TRA DỮ LIỆU MODEL
                # ==========================================

                schedule_debug(
                    "Bắt đầu schedule.full_clean()"
                )

                schedule.full_clean()

                schedule_debug(
                    "Hoàn thành schedule.full_clean()"
                )

                # ==========================================
                # LƯU LỊCH HỌC
                # ==========================================

                schedule_debug(
                    "Bắt đầu schedule.save()"
                )

                schedule.save()

                schedule_debug(
                    f"Đã lưu lịch ID={schedule.pk}"
                )

                # ==========================================
                # TẠO THÔNG BÁO LỊCH HỌC
                # ==========================================

                schedule_debug(
                    "Bắt đầu tạo thông báo."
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
                    "Hoàn thành tạo thông báo."
                )

                # ==========================================
                # THÊM LỊCH VÀO DANH SÁCH KẾT QUẢ
                # ==========================================

                created.append(schedule)

        schedule_debug(
            "Đã hoàn thành transaction."
        )

    # ======================================================
    # 11.4. XỬ LÝ LỖI NGHIỆP VỤ
    # ======================================================

    except ValidationError as exc:

        schedule_debug(
            f"Lỗi nghiệp vụ: "
            f"{' '.join(exc.messages)}"
        )

        raise

    # ======================================================
    # 11.5. XỬ LÝ LỖI HỆ THỐNG
    # ======================================================

    except Exception:

        schedule_debug(
            "Có lỗi trong quá trình tạo lịch."
        )

        traceback.print_exc()

        raise

    # ======================================================
    # 11.6. TRẢ VỀ DANH SÁCH LỊCH ĐÃ TẠO
    # ======================================================

    elapsed = time.monotonic() - started

    schedule_debug(
        f"Hoàn thành {len(created)} buổi học "
        f"sau {elapsed:.2f} giây."
    )

    return created