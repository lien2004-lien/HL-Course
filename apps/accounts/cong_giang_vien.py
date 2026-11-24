
from datetime import datetime, timedelta
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Prefetch, Q
from django.shortcuts import render
from django.utils import timezone

from apps.accounts.models import User
from apps.bai_tap.models import BaiTap, BaiNop
from apps.courses.models import Course, CourseClass, Schedule
from apps.diem_danh.models import DiemDanh
from apps.enrollments.models import Enrollment
from apps.notifications.models import Notification
from apps.payments.models import Payment


# ============================================================
# 1. PHÂN QUYỀN GIẢNG VIÊN
# ============================================================

def teacher_only(view):
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.role != User.Role.TEACHER:
            raise PermissionDenied(
                "Chỉ giảng viên được truy cập."
            )
        return view(request, *args, **kwargs)

    return wrapper


# ============================================================
# 2. LẤY DANH SÁCH ĐĂNG KÝ HỢP LỆ
# ============================================================

def eligible_enrollments(user):
    return (
        Enrollment.objects
        .filter(class_group__teacher=user)
        .filter(
            Q(course__price__lte=0)
            | Q(payment__status=Payment.Status.PAID)
        )
    )


# ============================================================
# 3. CONTEXT CHUNG CHO DASHBOARD GIẢNG VIÊN
# ============================================================

def base_context(request, active, title):
    return {
        "active_page": active,
        "page_title": title,
        "unread_count": Notification.objects.filter(
            recipient=request.user,
            is_read=False
        ).count(),
    }


def render_portal(request, page, title, **extra):
    context = base_context(request, page, title)
    context.update(extra)

    ten_trang = {
        "overview": "tong_quan",
        "courses": "khoa_hoc_cua_toi",
        "students": "quan_ly_hoc_vien",
        "assignments": "quan_ly_bai_tap",
        "grading": "cham_bai",
        "timetable": "thoi_khoa_bieu",
        "notifications": "thong_bao",
        "statistics": "thong_ke",
    }

    return render(
        request,
        f"accounts/giang_vien/{ten_trang[page]}.html",
        context
    )


# ============================================================
# 4. TRANG TỔNG QUAN GIẢNG VIÊN
# ============================================================

@teacher_only
def teacher_dashboard(request):
    user = request.user

    classes = CourseClass.objects.filter(
        teacher=user,
        is_active=True
    )

    enrollments = eligible_enrollments(user)

    now = timezone.localtime()

    upcoming = (
        Schedule.objects
        .filter(
            Q(teacher=user)
            | Q(class_group__teacher=user),
            class_date__isnull=False,
            status=Schedule.Status.SCHEDULED,
        )
        .filter(
            Q(class_date__gt=now.date())
            | Q(
                class_date=now.date(),
                end_time__gt=now.time()
            )
        )
        .select_related("class_group__course")
        .distinct()
        .order_by("class_date", "start_time")[:6]
    )

    submissions = BaiNop.objects.filter(
        bai_tap__lop_hoc__teacher=user,
        bai_tap__giang_vien=user
    )

    total_assignments = BaiTap.objects.filter(
        lop_hoc__teacher=user,
        giang_vien=user
    ).count()

    pending_grading = submissions.filter(
        diem__isnull=True,
        thoi_gian_cham__isnull=True
    ).count()

    return render_portal(
        request,
        "overview",
        "Tổng quan",
        total_classes=classes.count(),
        total_students=(
            enrollments
            .values("student_id")
            .distinct()
            .count()
        ),
        total_assignments=total_assignments,
        pending_grading=pending_grading,
        upcoming=upcoming
    )


# ============================================================
# 5. KHÓA HỌC CỦA TÔI
# ============================================================

@teacher_only
def teacher_courses(request):
    user = request.user

    courses = (
        Course.objects
        .filter(
            Q(teacher=user)
            | Q(classes__teacher=user)
        )
        .distinct()
        .order_by("title", "id")
    )

    classes = (
        CourseClass.objects
        .filter(teacher=user)
        .select_related("course")
        .order_by("course__title", "name", "id")
    )

    return render_portal(
        request,
        "courses",
        "Khóa học của tôi",
        courses=courses,
        classes=classes
    )


# ============================================================
# 6. QUẢN LÝ HỌC VIÊN
# ============================================================

@teacher_only
def teacher_students(request):
    user = request.user

    # Danh sách lớp mà giảng viên phụ trách.
    # Sắp xếp theo khóa học để thuận tiện hiển thị.
    classes = (
        CourseClass.objects
        .filter(teacher=user)
        .select_related("course")
        .order_by(
            "course__title",
            "course_id",
            "name",
            "id"
        )
    )

    # Mỗi khóa học chỉ xuất hiện một lần.
    # Chỉ lấy các khóa học có lớp thuộc giảng viên này.
    course_ids = (
        classes
        .values_list("course_id", flat=True)
        .distinct()
    )

    # Lấy toàn bộ lớp thuộc từng khóa học,
    # nhưng chỉ gồm lớp giảng viên đang phụ trách.
    khoa_hoc_giang_vien = (
        Course.objects
        .filter(id__in=course_ids)
        .prefetch_related(
            Prefetch(
                "classes",
                queryset=(
                    CourseClass.objects
                    .filter(teacher=user)
                    .order_by("name", "id")
                ),
                to_attr="lop_cua_giang_vien"
            )
        )
        .order_by("title", "id")
    )

    # Danh sách học viên đã đăng ký hợp lệ.
    enrollments = (
        eligible_enrollments(user)
        .select_related(
            "student",
            "class_group",
            "course"
        )
    )

    # Lọc theo lớp học.
    class_id = request.GET.get("class_id", "").strip()

    if class_id:
        if class_id.isdigit():
            enrollments = enrollments.filter(
                class_group_id=int(class_id)
            )
        else:
            enrollments = enrollments.none()

    enrollments = enrollments.order_by(
        "course__title",
        "class_group__name",
        "student__username"
    )

    return render_portal(
        request,
        "students",
        "Quản lý học viên",

        # Dùng cho bộ lọc lớp học.
        classes=classes,

        # Dùng cho bảng học viên.
        enrollments=enrollments,

        # Lớp được chọn.
        selected_class=class_id,

        # Dùng cho giao diện khóa học đóng/mở.
        khoa_hoc_giang_vien=khoa_hoc_giang_vien
    )


# ============================================================
# 7. QUẢN LÝ BÀI TẬP
# ============================================================

@teacher_only
def teacher_assignments(request):
    user = request.user

    classes = (
        CourseClass.objects
        .filter(
            teacher=user,
            is_active=True
        )
        .select_related("course")
        .order_by("course__title", "name")
    )

    assignments = (
        BaiTap.objects
        .filter(
            giang_vien=user,
            lop_hoc__teacher=user
        )
        .select_related("lop_hoc__course")
        .order_by("-ngay_tao")
    )

    return render_portal(
        request,
        "assignments",
        "Quản lý bài tập",
        classes=classes,
        assignments=assignments
    )


# ============================================================
# 8. CHẤM BÀI
# ============================================================

@teacher_only
def teacher_grading(request):
    user = request.user

    submissions = (
        BaiNop.objects
        .filter(
            bai_tap__giang_vien=user,
            bai_tap__lop_hoc__teacher=user
        )
        .select_related(
            "hoc_vien",
            "bai_tap__lop_hoc"
        )
        .order_by("-thoi_gian_nop")
    )

    status = request.GET.get("status", "pending")

    if status == "pending":
        submissions = submissions.filter(
            diem__isnull=True,
            thoi_gian_cham__isnull=True
        )

    elif status == "graded":
        submissions = submissions.filter(
            Q(diem__isnull=False)
            | Q(thoi_gian_cham__isnull=False)
        )

    return render_portal(
        request,
        "grading",
        "Chấm bài",
        submissions=submissions[:100],
        status=status
    )


# ============================================================
# 9. THỜI KHÓA BIỂU GIẢNG VIÊN
# ============================================================

@teacher_only
def teacher_timetable(request):
    user = request.user

    today = timezone.localdate()
    focus = today

    date_param = request.GET.get("date")

    if date_param:
        try:
            focus = datetime.strptime(
                date_param,
                "%Y-%m-%d"
            ).date()
        except ValueError:
            focus = today

    # Xác định thứ Hai và Chủ nhật của tuần.
    monday = focus - timedelta(
        days=focus.weekday()
    )

    sunday = monday + timedelta(days=6)

    # Lấy tất cả buổi học giảng viên phụ trách
    # trong tuần được chọn.
    sessions = list(
        Schedule.objects
        .filter(
            Q(teacher=user)
            | Q(class_group__teacher=user),
            class_date__range=(monday, sunday)
        )
        .select_related(
            "class_group",
            "class_group__course",
            "teacher"
        )
        .distinct()
        .order_by(
            "class_date",
            "start_time",
            "id"
        )
    )

    weekdays = [
        "Thứ Hai",
        "Thứ Ba",
        "Thứ Tư",
        "Thứ Năm",
        "Thứ Sáu",
        "Thứ Bảy",
        "Chủ nhật"
    ]

    # Nhóm buổi học theo ngày trước để tránh
    # phải duyệt toàn bộ lịch nhiều lần.
    sessions_by_date = {}

    for session in sessions:
        sessions_by_date.setdefault(
            session.class_date,
            []
        ).append(session)

    days = []

    for offset in range(7):
        current_date = monday + timedelta(
            days=offset
        )

        slots = {
            "morning": [],
            "afternoon": [],
            "evening": []
        }

        for session in sessions_by_date.get(
            current_date,
            []
        ):
            if session.start_time.hour < 12:
                key = "morning"

            elif session.start_time.hour < 18:
                key = "afternoon"

            else:
                key = "evening"

            slots[key].append(session)

        days.append({
            "date": current_date,
            "weekday": weekdays[offset],
            "slots": slots
        })

    return render_portal(
        request,
        "timetable",
        "Thời khóa biểu",
        days=days,
        monday=monday,
        sunday=sunday,
        prev_date=(
            monday - timedelta(days=7)
        ).isoformat(),
        next_date=(
            monday + timedelta(days=7)
        ).isoformat(),
        today_date=today.isoformat()
    )


# ============================================================
# 10. THÔNG BÁO
# ============================================================

@teacher_only
def teacher_notifications(request):
    user = request.user

    classes = (
        CourseClass.objects
        .filter(teacher=user)
        .select_related("course")
        .order_by("course__title", "name")
    )

    notifications = (
        Notification.objects
        .filter(
            sender=user,
            class_group__teacher=user
        )
        .select_related("class_group")
        .order_by("-created_at")[:80]
    )

    return render_portal(
        request,
        "notifications",
        "Thông báo",
        classes=classes,
        notifications=notifications
    )


# ============================================================
# 11. THỐNG KÊ
# ============================================================

@teacher_only
def teacher_statistics(request):
    user = request.user

    classes = list(
        CourseClass.objects
        .filter(teacher=user)
        .select_related("course")
        .order_by("course__title", "name")
    )

    eligible = eligible_enrollments(user)

    attendance = DiemDanh.objects.filter(
        lop_hoc__teacher=user
    )

    assignments = BaiTap.objects.filter(
        lop_hoc__teacher=user,
        giang_vien=user
    )

    submissions = BaiNop.objects.filter(
        bai_tap__lop_hoc__teacher=user,
        bai_tap__giang_vien=user
    )

    rows = []

    for item in classes:
        rows.append({
            "class_group": item,

            "students": (
                eligible
                .filter(class_group=item)
                .values("student_id")
                .distinct()
                .count()
            ),

            "sessions": (
                Schedule.objects
                .filter(class_group=item)
                .count()
            ),

            "present": (
                attendance
                .filter(
                    lop_hoc=item,
                    trang_thai__in=[
                        DiemDanh.TrangThai.CO_MAT,
                        DiemDanh.TrangThai.DI_MUON
                    ]
                )
                .count()
            ),

            "marked": (
                attendance
                .filter(lop_hoc=item)
                .count()
            ),
        })

    total_students = (
        eligible
        .values("student_id")
        .distinct()
        .count()
    )

    graded_submissions = submissions.filter(
        Q(diem__isnull=False)
        | Q(thoi_gian_cham__isnull=False)
    ).count()

    return render_portal(
        request,
        "statistics",
        "Thống kê",
        rows=rows,
        total_classes=len(classes),
        total_students=total_students,
        total_assignments=assignments.count(),
        total_submissions=submissions.count(),
        graded_submissions=graded_submissions
    )
