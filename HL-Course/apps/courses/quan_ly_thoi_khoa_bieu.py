from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.enrollments.models import Enrollment
from apps.payments.models import Payment

from .forms import RecurringScheduleForm, ScheduleForm
from .models import Course, CourseClass, Schedule
from .schedule_services import create_recurring_schedules, create_schedule_notifications


def _is_admin(user):
    return user.is_superuser or getattr(user, "role", "") == "admin"


def _schedule_queryset():
    return Schedule.objects.select_related(
        "class_group",
        "class_group__course",
        "teacher",
    )


def _parse_focus_date(request):
    value = request.GET.get("date")
    if not value:
        return timezone.localdate()

    try:
        return timezone.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return timezone.localdate()


def _resolve_period(focus_date, view_mode):
    if view_mode == "day":
        return focus_date, focus_date

    if view_mode == "month":
        start_date = focus_date.replace(day=1)
        if start_date.month == 12:
            next_month = start_date.replace(year=start_date.year + 1, month=1, day=1)
        else:
            next_month = start_date.replace(month=start_date.month + 1, day=1)
        return start_date, next_month - timedelta(days=1)

    start_date = focus_date - timedelta(days=focus_date.weekday())
    end_date = start_date + timedelta(days=6)
    return start_date, end_date


def _apply_filters(request, queryset):
    course_id = request.GET.get("course")
    class_id = request.GET.get("class_group")
    teacher_id = request.GET.get("teacher")
    status = request.GET.get("status")

    if course_id:
        queryset = queryset.filter(class_group__course_id=course_id)

    if class_id:
        queryset = queryset.filter(class_group_id=class_id)

    if teacher_id:
        queryset = queryset.filter(teacher_id=teacher_id)

    if status:
        queryset = queryset.filter(status=status)

    return queryset


def _eligible_student_class_ids(user):
    return list(
        Enrollment.objects.filter(student=user).filter(
            Q(payment__status=Payment.Status.PAID) | Q(course__price=0)
        ).exclude(
            class_group_id__isnull=True
        ).values_list("class_group_id", flat=True)
    )


@login_required
def admin_schedule_list(request):
    if not _is_admin(request.user):
        raise PermissionDenied("Bạn không có quyền quản lý thời khóa biểu.")

    view_mode = request.GET.get("view", "week")
    focus_date = _parse_focus_date(request)
    start_date, end_date = _resolve_period(focus_date, view_mode)

    queryset = _schedule_queryset().filter(
        class_date__isnull=False,
        class_date__range=(start_date, end_date),
    )
    queryset = _apply_filters(request, queryset)

    schedules = queryset.order_by("class_date", "start_time", "id")

    return render(
        request,
        "courses/admin_schedule_list.html",
        {
            "schedules": schedules,
            "courses": Course.objects.filter(is_active=True).order_by("title"),
            "classes": CourseClass.objects.filter(is_active=True).select_related("course").order_by("course__title", "name"),
            "teachers": request.user.__class__.objects.filter(role="teacher", is_active=True).order_by("username"),
            "status_choices": Schedule.Status.choices,
            "focus_date": focus_date,
            "start_date": start_date,
            "end_date": end_date,
            "view_mode": view_mode,
        },
    )


@login_required
def admin_schedule_create(request):
    if not _is_admin(request.user):
        raise PermissionDenied("Bạn không có quyền quản lý thời khóa biểu.")

    if request.method == "POST":
        form = ScheduleForm(request.POST)
        if form.is_valid():
            schedule = form.save(commit=False)
            schedule.teacher = form.cleaned_data.get("teacher") or schedule.class_group.teacher
            schedule.day_of_week = form.cleaned_data.get("day_of_week", "")

            if schedule.class_group and schedule.teacher and not schedule.class_group.teacher_id:
                schedule.class_group.teacher = schedule.teacher
                schedule.class_group.save(update_fields=["teacher"])

            if not schedule.room and schedule.location:
                schedule.room = schedule.location

            schedule.full_clean()
            schedule.save()

            create_schedule_notifications(
                schedule=schedule,
                actor=request.user,
                action_label="Tạo lịch học",
                detail_message="Admin đã tạo buổi học mới.",
            )

            messages.success(request, "Đã tạo buổi học thành công.")
            return redirect("courses:admin_schedule_list")
    else:
        form = ScheduleForm()

    return render(
        request,
        "courses/admin_schedule_form.html",
        {
            "form": form,
            "page_title": "Tạo buổi học",
            "submit_label": "Tạo lịch học",
        },
    )


@login_required
def admin_schedule_edit(request, schedule_id):
    if not _is_admin(request.user):
        raise PermissionDenied("Bạn không có quyền quản lý thời khóa biểu.")

    schedule = get_object_or_404(Schedule, id=schedule_id)

    if request.method == "POST":
        form = ScheduleForm(request.POST, instance=schedule)
        if form.is_valid():
            schedule = form.save(commit=False)
            schedule.teacher = form.cleaned_data.get("teacher") or schedule.class_group.teacher
            schedule.day_of_week = form.cleaned_data.get("day_of_week", "")
            if schedule.class_group and schedule.teacher and not schedule.class_group.teacher_id:
                schedule.class_group.teacher = schedule.teacher
                schedule.class_group.save(update_fields=["teacher"])
            if not schedule.room and schedule.location:
                schedule.room = schedule.location
            schedule.full_clean()
            schedule.save()

            create_schedule_notifications(
                schedule=schedule,
                actor=request.user,
                action_label="Cập nhật lịch học",
                detail_message="Admin đã chỉnh sửa thông tin buổi học.",
            )

            messages.success(request, "Đã cập nhật buổi học thành công.")
            return redirect("courses:admin_schedule_list")
    else:
        form = ScheduleForm(instance=schedule)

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


@login_required
@require_POST
def admin_schedule_cancel(request, schedule_id):
    if not _is_admin(request.user):
        raise PermissionDenied("Bạn không có quyền quản lý thời khóa biểu.")

    schedule = get_object_or_404(Schedule, id=schedule_id)
    reason = request.POST.get("reason", "").strip()

    schedule.status = Schedule.Status.CANCELLED
    schedule.cancelled_reason = reason
    schedule.save(update_fields=["status", "cancelled_reason", "updated_at"])

    create_schedule_notifications(
        schedule=schedule,
        actor=request.user,
        action_label="Hủy lịch học",
        detail_message=reason or "Buổi học đã bị hủy theo thông báo từ admin.",
    )

    messages.success(request, "Đã hủy buổi học và lưu lịch sử.")
    return redirect("courses:admin_schedule_list")


@login_required
def admin_schedule_create_recurring(request):
    if not _is_admin(request.user):
        raise PermissionDenied("Bạn không có quyền quản lý thời khóa biểu.")

    if request.method == "POST":
        form = RecurringScheduleForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            try:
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
            except Exception as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"Đã tạo {len(created)} buổi học định kỳ thành công.")
                return redirect("courses:admin_schedule_list")
    else:
        form = RecurringScheduleForm()

    return render(
        request,
        "courses/admin_schedule_recurring_form.html",
        {
            "form": form,
        },
    )


@login_required
def teacher_schedule_list(request):
    if getattr(request.user, "role", "") != "teacher":
        raise PermissionDenied("Chỉ giảng viên được xem lịch giảng dạy.")

    view_mode = request.GET.get("view", "week")
    focus_date = _parse_focus_date(request)
    start_date, end_date = _resolve_period(focus_date, view_mode)

    queryset = _schedule_queryset().filter(
        class_date__isnull=False,
        class_date__range=(start_date, end_date),
    ).filter(
        Q(teacher=request.user) | Q(class_group__teacher=request.user)
    ).distinct()

    queryset = _apply_filters(request, queryset)

    schedules = queryset.order_by("class_date", "start_time", "id")

    return render(
        request,
        "courses/teacher_schedule.html",
        {
            "schedules": schedules,
            "focus_date": focus_date,
            "start_date": start_date,
            "end_date": end_date,
            "view_mode": view_mode,
            "classes": CourseClass.objects.filter(teacher=request.user).order_by("name"),
            "status_choices": Schedule.Status.choices,
        },
    )


@login_required
def student_schedule_list(request):
    if getattr(request.user, "role", "") != "student":
        raise PermissionDenied("Chỉ học viên được xem thời khóa biểu của mình.")

    class_ids = _eligible_student_class_ids(request.user)

    view_mode = request.GET.get("view", "week")
    focus_date = _parse_focus_date(request)
    start_date, end_date = _resolve_period(focus_date, view_mode)

    queryset = _schedule_queryset().filter(
        class_date__isnull=False,
        class_date__range=(start_date, end_date),
        class_group_id__in=class_ids,
    )

    queryset = _apply_filters(request, queryset)
    schedules = queryset.order_by("class_date", "start_time", "id")

    return render(
        request,
        "courses/student_schedule.html",
        {
            "schedules": schedules,
            "focus_date": focus_date,
            "start_date": start_date,
            "end_date": end_date,
            "view_mode": view_mode,
            "classes": CourseClass.objects.filter(id__in=class_ids).select_related("course").order_by("course__title", "name"),
            "status_choices": Schedule.Status.choices,
        },
    )


@login_required
def schedule_detail(request, schedule_id):
    schedule = get_object_or_404(
        _schedule_queryset(),
        id=schedule_id,
    )

    user = request.user

    if _is_admin(user):
        allowed = True
    elif getattr(user, "role", "") == "teacher":
        allowed = schedule.teacher_id == user.id or schedule.class_group.teacher_id == user.id
    elif getattr(user, "role", "") == "student":
        allowed = schedule.class_group_id in _eligible_student_class_ids(user)
    else:
        allowed = False

    if not allowed:
        raise PermissionDenied("Bạn không có quyền xem buổi học này.")

    return render(
        request,
        "courses/schedule_detail.html",
        {"schedule": schedule},
    )
