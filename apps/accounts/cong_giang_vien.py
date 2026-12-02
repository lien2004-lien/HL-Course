from datetime import datetime, timedelta
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Prefetch, Q, F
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
# 2. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ============================================================

def open_classes():

    """
    Chỉ lấy những lớp chưa bị đóng và đã đủ
    sĩ số học viên thanh toán tối thiểu.
    """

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


def open_class_ids():

    return (
        open_classes()
        .order_by()
        .values_list("id", flat=True)
    )


# ============================================================
# 3. LẤY DANH SÁCH ĐĂNG KÝ HỢP LỆ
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
# 4. CONTEXT CHUNG CHO DASHBOARD GIẢNG VIÊN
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
        "attendance": "diem_danh",
        "notifications": "thong_bao",
        "statistics": "thong_ke",
    }

    return render(
        request,
        f"accounts/giang_vien/{ten_trang[page]}.html",
        context
    )


# ============================================================
# 5. TRANG TỔNG QUAN GIẢNG VIÊN
# ============================================================

@teacher_only
def teacher_dashboard(request):

    user = request.user

    # Tất cả lớp chưa bị đóng.

    classes = CourseClass.objects.filter(
        teacher=user,
        is_active=True
    )

    # Các lớp đã đủ sĩ số mở lớp.

    active_classes = open_classes().filter(
        teacher=user
    )

    enrollments = eligible_enrollments(user)

    now = timezone.localtime()

    # Chỉ hiển thị lịch của lớp đã mở.

    upcoming = (
        Schedule.objects
        .filter(
            Q(teacher=user)
            | Q(class_group__teacher=user),

            class_group_id__in=open_class_ids(),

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

    # Chỉ lấy bài nộp thuộc lớp đã mở.

    submissions = BaiNop.objects.filter(
        bai_tap__lop_hoc__teacher=user,
        bai_tap__giang_vien=user,
        bai_tap__lop_hoc_id__in=open_class_ids()
    )

    total_assignments = BaiTap.objects.filter(
        lop_hoc__teacher=user,
        giang_vien=user,
        lop_hoc_id__in=open_class_ids()
    ).count()

    pending_grading = submissions.filter(
        diem__isnull=True,
        thoi_gian_cham__isnull=True
    ).count()

    total_classes = classes.count()

    total_open_classes = active_classes.count()

    return render_portal(
        request,
        "overview",
        "Tổng quan",

        total_classes=total_classes,

        total_open_classes=total_open_classes,

        total_waiting_classes=(
            total_classes - total_open_classes
        ),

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
# 6. KHÓA HỌC CỦA TÔI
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

    # Vẫn hiển thị cả lớp đang chờ đủ sĩ số
    # để giảng viên theo dõi tình hình đăng ký.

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
# 7. QUẢN LÝ HỌC VIÊN
# ============================================================

@teacher_only
def teacher_students(request):

    user = request.user

    # Cho phép giảng viên xem danh sách học viên
    # kể cả khi lớp chưa đủ sĩ số.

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

    course_ids = (
        classes
        .values_list("course_id", flat=True)
        .distinct()
    )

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

    enrollments = (
        eligible_enrollments(user)
        .select_related(
            "student",
            "class_group",
            "course"
        )
    )

    class_id = request.GET.get(
        "class_id",
        ""
    ).strip()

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

        classes=classes,

        enrollments=enrollments,

        selected_class=class_id,

        khoa_hoc_giang_vien=khoa_hoc_giang_vien
    )


# ============================================================
# 8. QUẢN LÝ BÀI TẬP
# ============================================================

@teacher_only
def teacher_assignments(request):

    user = request.user

    # Chỉ hiển thị lớp đã đủ sĩ số để giao bài.

    classes = (
        open_classes()
        .filter(teacher=user)
        .select_related("course")
        .order_by("course__title", "name")
    )

    assignments = (
        BaiTap.objects
        .filter(
            giang_vien=user,
            lop_hoc__teacher=user,
            lop_hoc_id__in=open_class_ids()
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
# 9. CHẤM BÀI
# ============================================================

@teacher_only
def teacher_grading(request):

    user = request.user

    # --------------------------------------------------------
    # 9.1. Lấy bài nộp thuộc lớp đã mở
    # --------------------------------------------------------

    all_submissions = (
        BaiNop.objects
        .filter(
            bai_tap__giang_vien=user,
            bai_tap__lop_hoc__teacher=user,
            bai_tap__lop_hoc_id__in=open_class_ids()
        )
        .select_related(
            "hoc_vien",
            "bai_tap",
            "bai_tap__lop_hoc",
            "bai_tap__lop_hoc__course"
        )
        .order_by("-thoi_gian_nop", "-id")
    )

    # --------------------------------------------------------
    # 9.2. Phân loại bài chờ chấm và bài đã chấm
    # --------------------------------------------------------

    pending_submissions = all_submissions.filter(
        diem__isnull=True,
        thoi_gian_cham__isnull=True
    )

    graded_submissions = all_submissions.filter(
        Q(diem__isnull=False)
        | Q(thoi_gian_cham__isnull=False)
    )

    total_count = all_submissions.count()

    pending_count = pending_submissions.count()

    graded_count = graded_submissions.count()

    # --------------------------------------------------------
    # 9.3. Xác định trạng thái đang được chọn
    # --------------------------------------------------------

    status = request.GET.get(
        "status",
        "pending"
    )

    if status not in (
        "pending",
        "graded",
        "all"
    ):

        status = "pending"

    if status == "pending":

        submissions = pending_submissions

    elif status == "graded":

        submissions = graded_submissions

    else:

        submissions = all_submissions

    # --------------------------------------------------------
    # 9.4. Tìm kiếm bài nộp
    # --------------------------------------------------------

    keyword = request.GET.get(
        "q",
        ""
    ).strip()

    if keyword:

        submissions = submissions.filter(

            Q(hoc_vien__username__icontains=keyword)

            | Q(hoc_vien__first_name__icontains=keyword)

            | Q(hoc_vien__last_name__icontains=keyword)

            | Q(hoc_vien__email__icontains=keyword)

            | Q(bai_tap__tieu_de__icontains=keyword)

            | Q(
                bai_tap__lop_hoc__course__title__icontains=keyword
            )

            | Q(
                bai_tap__lop_hoc__name__icontains=keyword
            )
        )

    # --------------------------------------------------------
    # 9.5. Đếm số bài chờ chấm theo từng lớp
    # --------------------------------------------------------

    pending_by_class = {}

    pending_rows = (
        pending_submissions
        .order_by()
        .values("bai_tap__lop_hoc_id")
        .annotate(
            so_luong=Count("id")
        )
    )

    for row in pending_rows:

        pending_by_class[
            row["bai_tap__lop_hoc_id"]
        ] = row["so_luong"]

    # --------------------------------------------------------
    # 9.6. Nhóm bài nộp theo khóa học và lớp học
    # --------------------------------------------------------

    course_groups = {}

    for submission in submissions:

        lop_hoc = submission.bai_tap.lop_hoc

        course = lop_hoc.course

        if course.id not in course_groups:

            course_groups[course.id] = {

                "id": course.id,

                "title": course.title,

                "total": 0,

                "pending_count": 0,

                "classes": {},
            }

        course_group = course_groups[course.id]

        if lop_hoc.id not in course_group["classes"]:

            class_pending_count = pending_by_class.get(
                lop_hoc.id,
                0
            )

            course_group["classes"][lop_hoc.id] = {

                "id": lop_hoc.id,

                "name": lop_hoc.name,

                "total": 0,

                "pending_count": class_pending_count,

                "submissions": [],
            }

            course_group["pending_count"] += (
                class_pending_count
            )

        class_group = course_group["classes"][lop_hoc.id]

        class_group["submissions"].append(
            submission
        )

        class_group["total"] += 1

        course_group["total"] += 1

    # --------------------------------------------------------
    # 9.7. Sắp xếp danh sách khóa học
    # --------------------------------------------------------

    danh_sach_khoa_hoc = sorted(
        course_groups.values(),

        key=lambda item: (
            item["title"].lower(),
            item["id"]
        )
    )

    for course_group in danh_sach_khoa_hoc:

        course_group["classes"] = sorted(

            course_group["classes"].values(),

            key=lambda item: (
                item["name"].lower(),
                item["id"]
            )
        )

    filtered_count = sum(

        course["total"]

        for course in danh_sach_khoa_hoc
    )

    # --------------------------------------------------------
    # 9.8. Hiển thị giao diện chấm bài
    # --------------------------------------------------------

    return render_portal(
        request,
        "grading",
        "Chấm bài",

        course_groups=danh_sach_khoa_hoc,

        status=status,

        keyword=keyword,

        total_count=total_count,

        pending_count=pending_count,

        graded_count=graded_count,

        filtered_count=filtered_count
    )


# ============================================================
# 10. THỜI KHÓA BIỂU GIẢNG VIÊN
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

    monday = focus - timedelta(
        days=focus.weekday()
    )

    sunday = monday + timedelta(days=6)

    # Chỉ hiển thị lịch học của những lớp
    # đã đủ sĩ số tối thiểu.

    sessions = list(

        Schedule.objects
        .filter(
            Q(teacher=user)
            | Q(class_group__teacher=user),

            class_group_id__in=open_class_ids(),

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
# 11. ĐIỂM DANH HỌC VIÊN
# ============================================================

@teacher_only
def teacher_attendance(request):

    user = request.user

    scheduled_class_ids = (
        Schedule.objects
        .filter(teacher=user)
        .values_list(
            "class_group_id",
            flat=True
        )
    )

    # Chỉ lấy những lớp đã mở và thuộc phạm vi
    # giảng dạy của giảng viên hiện tại.

    classes = (
        open_classes()
        .filter(
            Q(teacher=user)
            | Q(id__in=scheduled_class_ids)
        )
        .select_related("course")
        .distinct()
        .order_by(
            "course__title",
            "course_id",
            "name",
            "id"
        )
    )

    course_ids = (
        classes
        .order_by()
        .values_list("course_id", flat=True)
        .distinct()
    )

    khoa_hoc_giang_vien = (
        Course.objects
        .filter(id__in=course_ids)
        .prefetch_related(
            Prefetch(
                "classes",
                queryset=classes,
                to_attr="lop_cua_giang_vien"
            )
        )
        .order_by("title", "id")
    )

    return render_portal(
        request,
        "attendance",
        "Điểm danh",

        classes=classes,

        khoa_hoc_giang_vien=khoa_hoc_giang_vien
    )


# ============================================================
# 12. THÔNG BÁO
# ============================================================

@teacher_only
def teacher_notifications(request):

    user = request.user

    # Chỉ cho phép chọn lớp đã đủ sĩ số
    # để gửi thông báo.

    classes = (
        open_classes()
        .filter(teacher=user)
        .select_related("course")
        .order_by("course__title", "name")
    )

    # Giữ nguyên lịch sử thông báo đã gửi.
    # Không xóa dữ liệu thông báo cũ.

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
# 13. THỐNG KÊ
# ============================================================

@teacher_only
def teacher_statistics(request):

    user = request.user

    # Giữ toàn bộ lớp để giảng viên theo dõi
    # cả lớp đang chờ và lớp đã hoạt động.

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