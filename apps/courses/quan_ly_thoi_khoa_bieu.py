from datetime import timedelta
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.enrollments.models import Enrollment
from apps.payments.models import Payment

from .forms import RecurringScheduleForm, ScheduleForm
from .models import Course, CourseClass, Schedule
from .schedule_services import (
    create_recurring_schedules,
    create_schedule_notifications,
    validate_class_open,
    get_next_session_number,
    build_session_title,
)


logger = logging.getLogger(__name__)


# ==========================================================
# 1. KIỂM TRA QUYỀN ADMIN
# ==========================================================

def _is_admin(user):

    return (
        user.is_superuser
        or getattr(user, "role", "") == "admin"
    )


# ==========================================================
# 2. LẤY DANH SÁCH LỚP ĐÃ ĐỦ ĐIỀU KIỆN MỞ
# ==========================================================

def _open_classes():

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
    )


def _open_class_ids():

    return (
        _open_classes()
        .order_by()
        .values_list("id", flat=True)
    )


# ==========================================================
# 3. QUERYSET LỊCH HỌC
# ==========================================================

def _schedule_queryset():

    return Schedule.objects.select_related(
        "class_group",
        "class_group__course",
        "teacher",
    )


# ==========================================================
# 4. GIỚI HẠN DANH SÁCH LỚP TRONG FORM
# ==========================================================

def _restrict_class_choices(form, current_class_id=None):

    if "class_group" not in form.fields:

        return form

    allowed_ids = _open_class_ids()

    if current_class_id:

        # Cho phép Admin giữ nguyên lớp của lịch cũ
        # để chỉnh sửa hoặc hủy lịch khi cần.

        queryset = CourseClass.objects.filter(
            Q(id__in=allowed_ids)
            | Q(id=current_class_id)
        )

    else:

        # Khi tạo lịch mới, chỉ được chọn lớp đã mở.

        queryset = CourseClass.objects.filter(
            id__in=allowed_ids
        )

    form.fields["class_group"].queryset = (
        queryset
        .select_related("course", "teacher")
        .order_by(
            "course__title",
            "name",
            "id",
        )
    )

    form.fields["class_group"].help_text = (
        "Chỉ được tạo lịch mới cho lớp "
        "đã đủ sĩ số tối thiểu."
    )

    return form


# ==========================================================
# 5. XÁC ĐỊNH NGÀY ĐANG XEM
# ==========================================================

def _parse_focus_date(request):

    value = request.GET.get("date")

    if not value:

        return timezone.localdate()

    try:

        return timezone.datetime.strptime(
            value,
            "%Y-%m-%d",
        ).date()

    except ValueError:

        return timezone.localdate()


# ==========================================================
# 6. XÁC ĐỊNH KHOẢNG THỜI GIAN HIỂN THỊ
# ==========================================================

def _resolve_period(focus_date, view_mode):

    if view_mode == "day":

        return focus_date, focus_date

    if view_mode == "month":

        start_date = focus_date.replace(day=1)

        if start_date.month == 12:

            next_month = start_date.replace(
                year=start_date.year + 1,
                month=1,
                day=1,
            )

        else:

            next_month = start_date.replace(
                month=start_date.month + 1,
                day=1,
            )

        return (
            start_date,
            next_month - timedelta(days=1),
        )

    start_date = focus_date - timedelta(
        days=focus_date.weekday()
    )

    end_date = start_date + timedelta(days=6)

    return start_date, end_date


# ==========================================================
# 7. ÁP DỤNG BỘ LỌC LỊCH HỌC
# ==========================================================

def _apply_filters(
    request,
    queryset,
    auto_completed=False,
):

    course_id = request.GET.get("course")

    class_id = request.GET.get("class_group")

    teacher_id = request.GET.get("teacher")

    status = request.GET.get("status")

    if course_id:

        if course_id.isdigit():

            queryset = queryset.filter(
                class_group__course_id=int(course_id)
            )

        else:

            queryset = queryset.none()

    if class_id:

        if class_id.isdigit():

            queryset = queryset.filter(
                class_group_id=int(class_id)
            )

        else:

            queryset = queryset.none()

    if teacher_id:

        if teacher_id.isdigit():

            queryset = queryset.filter(
                teacher_id=int(teacher_id)
            )

        else:

            queryset = queryset.none()

    if status:

        if (
            auto_completed
            and status == Schedule.Status.COMPLETED
        ):

            today = timezone.localdate()

            queryset = queryset.filter(

                Q(
                    status=Schedule.Status.COMPLETED
                )

                | (

                    Q(class_date__lt=today)

                    & ~Q(
                        status=Schedule.Status.CANCELLED
                    )

                )
            )

        else:

            queryset = queryset.filter(
                status=status
            )

    return queryset


# ==========================================================
# 8. LẤY DANH SÁCH LỚP HỌC VIÊN ĐƯỢC PHÉP XEM
# ==========================================================

def _eligible_student_class_ids(user):

    return list(

        Enrollment.objects
        .filter(
            student=user,
            class_group_id__in=_open_class_ids(),
        )
        .filter(

            Q(
                payment__status=Payment.Status.PAID
            )

            | Q(course__price=0)

        )
        .exclude(
            class_group_id__isnull=True
        )
        .order_by()
        .values_list(
            "class_group_id",
            flat=True,
        )
        .distinct()

    )


# ==========================================================
# 9. ADMIN XEM DANH SÁCH LỊCH HỌC
# ==========================================================

@login_required
def admin_schedule_list(request):

    if not _is_admin(request.user):

        raise PermissionDenied(
            "Bạn không có quyền quản lý thời khóa biểu."
        )

    view_mode = request.GET.get(
        "view",
        "week",
    )

    focus_date = _parse_focus_date(request)

    start_date, end_date = _resolve_period(
        focus_date,
        view_mode,
    )

    # Admin được xem toàn bộ lịch học,
    # kể cả lịch của lớp đang chờ hoặc đã đóng.

    queryset = _schedule_queryset().filter(
        class_date__isnull=False,
        class_date__range=(
            start_date,
            end_date,
        ),
    )

    queryset = _apply_filters(
        request,
        queryset,
    )

    schedules = queryset.order_by(
        "class_date",
        "start_time",
        "id",
    )

    return render(
        request,
        "courses/admin_schedule_list.html",
        {

            "schedules": schedules,

            "courses": (
                Course.objects
                .filter(is_active=True)
                .order_by("title")
            ),

            "classes": (
                CourseClass.objects
                .select_related("course")
                .order_by(
                    "course__title",
                    "name",
                )
            ),

            "teachers": (
                request.user.__class__.objects
                .filter(
                    role="teacher",
                    is_active=True,
                )
                .order_by("username")
            ),

            "status_choices": Schedule.Status.choices,

            "focus_date": focus_date,

            "start_date": start_date,

            "end_date": end_date,

            "view_mode": view_mode,

        },
    )


# ==========================================================
# 10. ADMIN TẠO BUỔI HỌC ĐƠN LẺ
# ==========================================================

@login_required
def admin_schedule_create(request):

    if not _is_admin(request.user):

        raise PermissionDenied(
            "Bạn không có quyền quản lý thời khóa biểu."
        )

    if request.method == "POST":

        form = ScheduleForm(request.POST)

        form = _restrict_class_choices(form)

        if form.is_valid():

            try:

                with transaction.atomic():

                    schedule = form.save(
                        commit=False
                    )

                    # ======================================
                    # KHÓA KHÓA HỌC
                    # ======================================

                    course_id = (
                        schedule.class_group.course_id
                    )

                    Course.objects.select_for_update().get(
                        pk=course_id
                    )

                    # ======================================
                    # KHÓA VÀ ĐỌC LẠI LỚP
                    # ======================================

                    class_group = (
                        CourseClass.objects
                        .select_for_update()
                        .get(
                            pk=schedule.class_group_id,
                            course_id=course_id,
                        )
                    )

                    # ======================================
                    # KIỂM TRA ĐIỀU KIỆN MỞ LỚP
                    # ======================================

                    validate_class_open(
                        class_group
                    )

                    schedule.class_group = (
                        class_group
                    )

                    # ======================================
                    # XÁC ĐỊNH GIẢNG VIÊN
                    # ======================================

                    schedule.teacher = (
                        form.cleaned_data.get("teacher")
                        or class_group.teacher
                    )

                    schedule.day_of_week = (
                        form.cleaned_data.get(
                            "day_of_week",
                            "",
                        )
                    )

                    # Phân công giảng viên nếu lớp
                    # chưa có giảng viên phụ trách.

                    if (
                        schedule.teacher
                        and not class_group.teacher_id
                    ):

                        class_group.teacher = (
                            schedule.teacher
                        )

                        class_group.save(
                            update_fields=["teacher"]
                        )

                    # ======================================
                    # CHUẨN HÓA PHÒNG HỌC
                    # ======================================

                    if (
                        not schedule.room
                        and schedule.location
                    ):

                        schedule.room = (
                            schedule.location
                        )

                    # ======================================
                    # TỰ ĐỘNG ĐÁNH SỐ BUỔI HỌC
                    # ======================================

                    next_session_number = (
                        get_next_session_number(
                            class_group
                        )
                    )

                    schedule.title = (
                        build_session_title(
                            next_session_number,
                            schedule.title,
                        )
                    )

                    # ======================================
                    # KIỂM TRA VÀ LƯU LỊCH
                    # ======================================

                    schedule.full_clean()

                    schedule.save()

                    # ======================================
                    # GỬI THÔNG BÁO LỊCH HỌC
                    # ======================================

                    create_schedule_notifications(
                        schedule=schedule,

                        actor=request.user,

                        action_label="Tạo lịch học",

                        detail_message=(
                            "Admin đã tạo buổi học mới."
                        ),
                    )

            except ValidationError as exc:

                form.add_error(
                    None,
                    " ".join(exc.messages),
                )

            except Exception:

                logger.exception(
                    "Lỗi khi tạo buổi học"
                )

                form.add_error(
                    None,
                    (
                        "Không thể tạo buổi học. "
                        "Vui lòng kiểm tra lại thông tin."
                    ),
                )

            else:

                messages.success(
                    request,
                    "Đã tạo buổi học thành công.",
                )

                return redirect(
                    "courses:admin_schedule_list"
                )

    else:

        form = ScheduleForm()

        form = _restrict_class_choices(form)

    return render(
        request,
        "courses/admin_schedule_form.html",
        {

            "form": form,

            "page_title": "Tạo buổi học",

            "submit_label": "Tạo lịch học",

        },
    )


# ==========================================================
# 11. ADMIN CHỈNH SỬA BUỔI HỌC
# ==========================================================

@login_required
def admin_schedule_edit(request, schedule_id):

    if not _is_admin(request.user):

        raise PermissionDenied(
            "Bạn không có quyền quản lý thời khóa biểu."
        )

    schedule = get_object_or_404(
        Schedule,
        id=schedule_id,
    )

    # Lưu ID lớp ban đầu trước khi form thay đổi
    # dữ liệu của đối tượng schedule.

    original_class_id = schedule.class_group_id

    if request.method == "POST":

        form = ScheduleForm(
            request.POST,
            instance=schedule,
        )

        form = _restrict_class_choices(
            form,
            current_class_id=original_class_id,
        )

        if form.is_valid():

            try:

                with transaction.atomic():

                    schedule = form.save(
                        commit=False
                    )

                    course_id = (
                        schedule.class_group.course_id
                    )

                    # Khóa khóa học và lớp cần cập nhật.

                    Course.objects.select_for_update().get(
                        pk=course_id
                    )

                    class_group = (
                        CourseClass.objects
                        .select_for_update()
                        .get(
                            pk=schedule.class_group_id,
                            course_id=course_id,
                        )
                    )

                    # ======================================
                    # KIỂM TRA KHI CHUYỂN SANG LỚP KHÁC
                    # ======================================

                    # Nếu chuyển lịch sang lớp khác,
                    # lớp mới phải đủ điều kiện mở.

                    if (
                        class_group.id
                        != original_class_id
                    ):

                        validate_class_open(
                            class_group
                        )

                    schedule.class_group = (
                        class_group
                    )

                    # ======================================
                    # CẬP NHẬT GIẢNG VIÊN
                    # ======================================

                    schedule.teacher = (
                        form.cleaned_data.get("teacher")
                        or class_group.teacher
                    )

                    schedule.day_of_week = (
                        form.cleaned_data.get(
                            "day_of_week",
                            "",
                        )
                    )

                    if (
                        schedule.teacher
                        and not class_group.teacher_id
                    ):

                        class_group.teacher = (
                            schedule.teacher
                        )

                        class_group.save(
                            update_fields=["teacher"]
                        )

                    # ======================================
                    # CHUẨN HÓA PHÒNG HỌC
                    # ======================================

                    if (
                        not schedule.room
                        and schedule.location
                    ):

                        schedule.room = (
                            schedule.location
                        )

                    # ======================================
                    # KIỂM TRA VÀ LƯU THAY ĐỔI
                    # ======================================

                    schedule.full_clean()

                    schedule.save()

                    # ======================================
                    # THÔNG BÁO CẬP NHẬT LỊCH HỌC
                    # ======================================

                    # Chỉ gửi thông báo cập nhật nếu
                    # lớp đang đủ điều kiện hoạt động.

                    if class_group.is_open:

                        create_schedule_notifications(
                            schedule=schedule,

                            actor=request.user,

                            action_label=(
                                "Cập nhật lịch học"
                            ),

                            detail_message=(
                                "Admin đã chỉnh sửa "
                                "thông tin buổi học."
                            ),
                        )

            except ValidationError as exc:

                form.add_error(
                    None,
                    " ".join(exc.messages),
                )

            except Exception:

                logger.exception(
                    "Lỗi khi cập nhật buổi học"
                )

                form.add_error(
                    None,
                    (
                        "Không thể cập nhật buổi học. "
                        "Vui lòng kiểm tra lại thông tin."
                    ),
                )

            else:

                messages.success(
                    request,
                    "Đã cập nhật buổi học thành công.",
                )

                return redirect(
                    "courses:admin_schedule_list"
                )

    else:

        form = ScheduleForm(
            instance=schedule
        )

        form = _restrict_class_choices(
            form,
            current_class_id=original_class_id,
        )

    return render(
        request,
        "courses/admin_schedule_form.html",
        {

            "form": form,

            "page_title": "Cập nhật buổi học",

            "submit_label": "Lưu thay đổi",

            "schedule": schedule,

        },
    )


# ==========================================================
# 12. ADMIN HỦY BUỔI HỌC
# ==========================================================

@login_required
@require_POST
def admin_schedule_cancel(request, schedule_id):

    if not _is_admin(request.user):

        raise PermissionDenied(
            "Bạn không có quyền quản lý thời khóa biểu."
        )

    reason = request.POST.get(
        "reason",
        "",
    ).strip()

    with transaction.atomic():

        schedule = get_object_or_404(
            Schedule.objects.select_for_update(),
            id=schedule_id,
        )

        # Tránh hủy và gửi thông báo nhiều lần.

        if schedule.status == Schedule.Status.CANCELLED:

            messages.warning(
                request,
                "Buổi học này đã được hủy trước đó.",
            )

            return redirect(
                "courses:admin_schedule_list"
            )

        # Admin vẫn được phép hủy lịch cũ
        # của lớp chưa mở hoặc đã đóng.

        schedule.status = (
            Schedule.Status.CANCELLED
        )

        schedule.cancelled_reason = reason

        schedule.save(
            update_fields=[
                "status",
                "cancelled_reason",
                "updated_at",
            ]
        )

        # Giữ thông báo hủy lịch để người nhận
        # biết lịch học trước đó không còn hiệu lực.

        create_schedule_notifications(
            schedule=schedule,

            actor=request.user,

            action_label="Hủy lịch học",

            detail_message=(
                reason
                or (
                    "Buổi học đã bị hủy "
                    "theo thông báo từ admin."
                )
            ),
        )

    messages.success(
        request,
        "Đã hủy buổi học và lưu lịch sử.",
    )

    return redirect(
        "courses:admin_schedule_list"
    )


# ==========================================================
# 13. ADMIN TẠO LỊCH HỌC ĐỊNH KỲ
# ==========================================================

@login_required
def admin_schedule_create_recurring(request):

    if not _is_admin(request.user):

        raise PermissionDenied(
            "Bạn không có quyền quản lý thời khóa biểu."
        )

    if request.method == "POST":

        form = RecurringScheduleForm(
            request.POST
        )

        form = _restrict_class_choices(form)

        if form.is_valid():

            data = form.cleaned_data

            try:

                # Kiểm tra điều kiện mở lớp.

                validate_class_open(
                    data["class_group"]
                )

                # Service sẽ kiểm tra lại điều kiện
                # mở lớp bên trong transaction.

                created = create_recurring_schedules(

                    class_group=data["class_group"],

                    teacher=data["teacher"],

                    start_date=data["start_date"],

                    end_date=data["end_date"],

                    weekdays=data["weekdays"],

                    start_time=data["start_time"],

                    end_time=data["end_time"],

                    delivery_mode=data["delivery_mode"],

                    location=data["location"],

                    meeting_link=data["meeting_link"],

                    title=data["title"],

                    content=data["content"],

                    note=data["note"],

                    actor=request.user,

                )

            except ValidationError as exc:

                form.add_error(
                    None,
                    " ".join(exc.messages),
                )

            except Exception:

                logger.exception(
                    "Lỗi khi tạo lịch học định kỳ"
                )

                form.add_error(
                    None,
                    (
                        "Không thể tạo lịch học định kỳ. "
                        "Vui lòng kiểm tra lại thông tin."
                    ),
                )

            else:

                messages.success(
                    request,
                    (
                        f"Đã tạo {len(created)} "
                        f"buổi học định kỳ thành công."
                    ),
                )

                return redirect(
                    "courses:admin_schedule_list"
                )

    else:

        form = RecurringScheduleForm()

        form = _restrict_class_choices(form)

    return render(
        request,
        "courses/admin_schedule_recurring_form.html",
        {

            "form": form,

        },
    )


# ==========================================================
# 14. XÂY DỰNG GIAO DIỆN LỊCH HỌC THEO TUẦN
# ==========================================================

def _weekly_calendar_context(
    request,
    queryset,
    classes,
    title,
):

    # Bảng 7 ngày từ Thứ Hai đến Chủ nhật.
    # Tổng hợp lịch của các lớp được phép xem.

    focus_date = _parse_focus_date(request)

    start_date, end_date = _resolve_period(
        focus_date,
        "week",
    )

    queryset = queryset.filter(
        class_date__range=(
            start_date,
            end_date,
        ),
    )

    queryset = _apply_filters(
        request,
        queryset,
        auto_completed=True,
    )

    schedules = list(

        queryset.order_by(
            "class_date",
            "start_time",
            "id",
        )

    )

    # ======================================================
    # 14.1. TẠO DANH SÁCH NGÀY TRONG TUẦN
    # ======================================================

    days = []

    today = timezone.localdate()

    for offset in range(7):

        date = start_date + timedelta(
            days=offset
        )

        days.append({

            "date": date,

            "label": (
                "Chủ nhật"
                if offset == 6
                else f"Thứ {offset + 2}"
            ),

            "is_today": date == today,

        })

    # ======================================================
    # 14.2. PHÂN CHIA CA HỌC
    # ======================================================

    sessions_by_slot = {}

    for schedule in schedules:

        hour = schedule.start_time.hour

        if hour < 12:

            slot = "morning"

        elif hour < 17:

            slot = "afternoon"

        else:

            slot = "evening"

        sessions_by_slot.setdefault(
            (
                slot,
                schedule.class_date,
            ),
            [],
        ).append(schedule)

    # ======================================================
    # 14.3. TẠO CÁC HÀNG CỦA THỜI KHÓA BIỂU
    # ======================================================

    rows = []

    for key, label in (

        ("morning", "Sáng"),

        ("afternoon", "Chiều"),

        ("evening", "Tối"),

    ):

        rows.append({

            "label": label,

            "cells": [

                {

                    "date": day["date"],

                    "schedules": (
                        sessions_by_slot.get(
                            (
                                key,
                                day["date"],
                            ),
                            [],
                        )
                    ),

                }

                for day in days

            ],

        })

    # ======================================================
    # 14.4. GIỮ BỘ LỌC KHI CHUYỂN TUẦN
    # ======================================================

    query = request.GET.copy()

    query.pop("date", None)

    query.pop("view", None)

    suffix = query.urlencode()

    suffix = (
        "&" + suffix
    ) if suffix else ""

    # ======================================================
    # 14.5. DỮ LIỆU TRUYỀN SANG TEMPLATE
    # ======================================================

    return {

        "days": days,

        "calendar_rows": rows,

        "schedules": schedules,

        "classes": classes,

        "status_choices": Schedule.Status.choices,

        "focus_date": focus_date,

        "start_date": start_date,

        "end_date": end_date,

        "prev_date": (
            start_date - timedelta(days=7)
        ),

        "next_date": (
            start_date + timedelta(days=7)
        ),

        "today": today,

        "filter_suffix": suffix,

        "page_title": title,

        "selected_class": request.GET.get(
            "class_group",
            "",
        ),

        "selected_status": request.GET.get(
            "status",
            "",
        ),

    }


# ==========================================================
# 15. GIẢNG VIÊN XEM THỜI KHÓA BIỂU
# ==========================================================

@login_required
def teacher_schedule_list(request):

    if getattr(request.user, "role", "") != "teacher":

        raise PermissionDenied(
            "Chỉ giảng viên được xem lịch giảng dạy."
        )

    # Chỉ hiển thị lịch thuộc phạm vi giảng dạy
    # và lớp đã đủ điều kiện mở.

    queryset = (
        _schedule_queryset()
        .filter(

            Q(teacher=request.user)

            | Q(
                class_group__teacher=request.user
            ),

            class_group_id__in=_open_class_ids(),

            class_date__isnull=False,

        )
        .distinct()
    )

    class_ids = (
        queryset
        .order_by()
        .values_list(
            "class_group_id",
            flat=True,
        )
    )

    classes = (
        CourseClass.objects
        .filter(
            id__in=class_ids
        )
        .select_related("course")
        .distinct()
        .order_by(
            "course__title",
            "name",
        )
    )

    context = _weekly_calendar_context(

        request,

        queryset,

        classes,

        "Lịch giảng dạy theo tuần",

    )

    return render(
        request,
        "courses/teacher_schedule.html",
        context,
    )


# ==========================================================
# 16. HỌC VIÊN XEM THỜI KHÓA BIỂU
# ==========================================================

@login_required
def student_schedule_list(request):

    if getattr(request.user, "role", "") != "student":

        raise PermissionDenied(
            "Chỉ học viên được xem thời khóa biểu của mình."
        )

    # Chỉ lấy các lớp học viên đã đăng ký,
    # đủ điều kiện học và đã được mở lớp.

    class_ids = _eligible_student_class_ids(
        request.user
    )

    queryset = _schedule_queryset().filter(

        class_date__isnull=False,

        class_group_id__in=class_ids,

    )

    classes = (
        CourseClass.objects
        .filter(
            id__in=class_ids
        )
        .select_related("course")
        .order_by(
            "course__title",
            "name",
        )
    )

    context = _weekly_calendar_context(

        request,

        queryset,

        classes,

        "Thời khóa biểu của tôi",

    )

    return render(
        request,
        "courses/student_schedule.html",
        context,
    )


# ==========================================================
# 17. XEM CHI TIẾT BUỔI HỌC
# ==========================================================

@login_required
def schedule_detail(request, schedule_id):

    schedule = get_object_or_404(

        _schedule_queryset(),

        id=schedule_id,

    )

    user = request.user

    # ======================================================
    # 17.1. KIỂM TRA QUYỀN XEM BUỔI HỌC
    # ======================================================

    if _is_admin(user):

        allowed = True

    elif getattr(user, "role", "") == "teacher":

        allowed = (

            schedule.teacher_id == user.id

            or schedule.class_group.teacher_id == user.id

        )

    elif getattr(user, "role", "") == "student":

        allowed = (

            schedule.class_group_id

            in _eligible_student_class_ids(user)

        )

    else:

        allowed = False

    if not allowed:

        raise PermissionDenied(
            "Bạn không có quyền xem buổi học này."
        )

    # ======================================================
    # 17.2. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Admin được xem lịch cũ để quản lý.
    #
    # Giảng viên và học viên chỉ được xem
    # khi lớp đã đủ sĩ số tối thiểu.
    #
    # Kiểm tra tại backend để ngăn truy cập
    # trực tiếp bằng đường dẫn URL.

    if not _is_admin(user):

        class_group = schedule.class_group

        if not class_group.is_active:

            raise PermissionDenied(
                "Lớp học đã đóng. "
                "Không thể xem chi tiết buổi học."
            )

        if not class_group.is_open:

            raise PermissionDenied(
                "Lớp học chưa đủ sĩ số tối thiểu "
                "để tổ chức giảng dạy."
            )

    # ======================================================
    # 17.3. HIỂN THỊ CHI TIẾT BUỔI HỌC
    # ======================================================

    return render(
        request,
        "courses/schedule_detail.html",
        {

            "schedule": schedule,

        },
    )