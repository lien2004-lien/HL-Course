from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.courses.models import CourseClass
from apps.payments.models import Payment
from apps.notifications.models import Notification


# ==========================================================
# GỬI THỜI KHÓA BIỂU CHO HỌC VIÊN
# ==========================================================

@login_required
@require_POST
def send_class_schedule(request, class_id):

    # ======================================================
    # 1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != "teacher":
        raise PermissionDenied(
            "Chỉ giảng viên được gửi thời khóa biểu."
        )

    teacher = request.user

    # ======================================================
    # 2. KIỂM TRA LỚP ĐƯỢC PHÂN CÔNG
    # ======================================================

    class_group = get_object_or_404(
        CourseClass.objects.select_related("course"),
        id=class_id,
        teacher=teacher,
        is_active=True,
    )

    # ======================================================
    # 3. LẤY THỜI KHÓA BIỂU
    # ======================================================

    schedules = list(
        class_group.schedules
        .exclude(status="cancelled")
        .order_by(
            "class_date",
            "start_time",
            "id",
        )
    )

    if not schedules:

        messages.warning(
            request,
            "Lớp chưa có thời khóa biểu hợp lệ do Admin tạo."
        )

        return redirect("accounts:teacher_dashboard")

    # ======================================================
    # 4. LẤY HỌC VIÊN ĐÃ THANH TOÁN
    # ======================================================

    student_ids = list(
        class_group.enrollments
        .filter(
            payment__status=Payment.Status.PAID
        )
        .values_list(
            "student_id",
            flat=True,
        )
        .distinct()
    )

    if not student_ids:

        messages.warning(
            request,
            "Lớp chưa có học viên đã thanh toán."
        )

        return redirect("accounts:teacher_dashboard")

    # ======================================================
    # 5. TẠO NỘI DUNG THỜI KHÓA BIỂU
    # ======================================================

    schedule_lines = []

    for schedule in schedules:

        if schedule.class_date:

            day_text = schedule.class_date.strftime(
                "%d/%m/%Y"
            )

        else:

            day_text = str(schedule.day_of_week)

        start_text = schedule.start_time.strftime("%H:%M")
        end_text = schedule.end_time.strftime("%H:%M")

        line = (
            f"{day_text}: "
            f"{start_text} - {end_text}"
        )

        if (
            schedule.delivery_mode == "online"
            and schedule.meeting_link
        ):

            line += (
                f" | Online: {schedule.meeting_link}"
            )

        elif schedule.location or schedule.room:

            line += (
                f" | Phòng: "
                f"{schedule.location or schedule.room}"
            )

        if schedule.note:

            line += (
                f" | Ghi chú: {schedule.note}"
            )

        schedule_lines.append(line)

    # ======================================================
    # 6. TẠO THÔNG BÁO
    # ======================================================

    content = (
        f"Thời khóa biểu lớp {class_group.name}\n"
        f"Khóa học: {class_group.course.title}\n\n"
        + "\n".join(schedule_lines)
    )

    notification_title = "Thông báo thời khóa biểu"

    # ======================================================
    # 7. KIỂM TRA HỌC VIÊN ĐÃ NHẬN CÙNG NỘI DUNG
    # ======================================================

    previously_notified_ids = set(
        Notification.objects.filter(
            recipient_id__in=student_ids,
            class_group=class_group,
            title=notification_title,
            message=content,
        ).values_list(
            "recipient_id",
            flat=True,
        )
    )

    new_student_ids = [
        student_id
        for student_id in student_ids
        if student_id not in previously_notified_ids
    ]

    # ======================================================
    # 8. KIỂM TRA THÔNG BÁO TRÙNG
    # ======================================================

    if not new_student_ids:

        messages.info(
            request,
            "Tất cả học viên đã nhận thời khóa biểu này. "
            "Không cần gửi lại."
        )

        return redirect("accounts:teacher_dashboard")

    # ======================================================
    # 9. LƯU THÔNG BÁO
    # ======================================================

    with transaction.atomic():

        Notification.objects.bulk_create(
            [
                Notification(
                    recipient_id=student_id,
                    sender=teacher,
                    class_group=class_group,
                    title=notification_title,
                    message=content,
                )
                for student_id in new_student_ids
            ]
        )

    # ======================================================
    # 10. HIỂN THỊ KẾT QUẢ
    # ======================================================

    skipped_count = (
        len(student_ids) - len(new_student_ids)
    )

    if skipped_count > 0:

        messages.success(
            request,
            f"Đã gửi thời khóa biểu cho "
            f"{len(new_student_ids)} học viên mới. "
            f"Bỏ qua {skipped_count} học viên "
            f"đã nhận cùng nội dung."
        )

    else:

        messages.success(
            request,
            f"Đã gửi thời khóa biểu thành công "
            f"cho {len(new_student_ids)} học viên."
        )

    return redirect("accounts:teacher_dashboard")