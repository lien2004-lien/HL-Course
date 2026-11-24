
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass, Schedule
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


# ==========================================================
# DASHBOARD GIẢNG VIÊN
# ==========================================================

@login_required
def teacher_legacy_dashboard(request):

    # ======================================================
    # 1. KIỂM TRA QUYỀN TRUY CẬP
    # ======================================================

    if request.user.role != "teacher":
        return redirect("home")

    teacher = request.user

    # ======================================================
    # 2. DANH SÁCH KHÓA HỌC CỦA GIẢNG VIÊN
    # ======================================================

    courses = (
        Course.objects
        .filter(
            Q(teacher=teacher) |
            Q(classes__teacher=teacher),
            is_active=True,
        )
        .distinct()
        .order_by("title")
    )

    # ======================================================
    # 3. DANH SÁCH LỚP ĐƯỢC PHÂN CÔNG
    # ======================================================

    classes = (
        CourseClass.objects
        .filter(
            teacher=teacher,
            is_active=True,
        )
        .select_related(
            "course",
            "teacher",
        )
        .prefetch_related(
            "schedules",
        )
        .annotate(
            paid_student_count=Count(
                "enrollments__student_id",
                filter=Q(
                    enrollments__payment__status=Payment.Status.PAID
                ),
                distinct=True,
            )
        )
        .order_by(
            "course__title",
            "name",
        )
    )

    # ======================================================
    # 4. DANH SÁCH HỌC VIÊN ĐÃ THANH TOÁN
    # ======================================================

    students = (
        User.objects
        .filter(
            role="student",
            enrollments__class_group__teacher=teacher,
            enrollments__class_group__is_active=True,
            enrollments__payment__status=Payment.Status.PAID,
        )
        .distinct()
        .order_by("username")
    )

    # ======================================================
    # 5. LẤY THÔNG TIN BỘ LỌC
    # ======================================================

    course_id = request.GET.get("course_id", "").strip()
    student_id = request.GET.get("student_id", "").strip()

    # ======================================================
    # 6. DANH SÁCH ĐĂNG KÝ HỌC
    # ======================================================

    filtered_enrollments = (
        Enrollment.objects
        .filter(
            class_group__teacher=teacher,
            class_group__is_active=True,
            payment__status=Payment.Status.PAID,
        )
        .select_related(
            "student",
            "course",
            "class_group",
        )
        .order_by("-enrolled_at")
    )

    # ======================================================
    # 7. LỌC THEO KHÓA HỌC
    # ======================================================

    if course_id:

        if course_id.isdigit():

            course_pk = int(course_id)

            filtered_enrollments = (
                filtered_enrollments.filter(
                    course_id=course_pk
                )
            )

            classes = classes.filter(
                course_id=course_pk
            )

        else:

            filtered_enrollments = (
                filtered_enrollments.none()
            )

            classes = classes.none()

    # ======================================================
    # 8. LỌC THEO HỌC VIÊN
    # ======================================================

    if student_id:

        if student_id.isdigit():

            student_pk = int(student_id)

            filtered_enrollments = (
                filtered_enrollments.filter(
                    student_id=student_pk
                )
            )

            classes = (
                classes
                .filter(
                    enrollments__student_id=student_pk,
                    enrollments__payment__status=Payment.Status.PAID,
                )
                .distinct()
            )

        else:

            filtered_enrollments = (
                filtered_enrollments.none()
            )

            classes = classes.none()

    # ======================================================
    # 9. THỐNG KÊ SỐ LỚP VÀ HỌC VIÊN
    # ======================================================

    class_list = list(classes)

    today = timezone.localdate()
    current_time = timezone.localtime().time()

    for class_group in class_list:
        for schedule in class_group.schedules.all():

            if schedule.status == Schedule.Status.CANCELLED:
                display_status = "Đã hủy"

            elif not schedule.class_date:
                display_status = schedule.get_status_display()

            elif schedule.status == Schedule.Status.COMPLETED:
                display_status = "Đã hoàn thành"

            elif schedule.class_date < today:
                display_status = "Đã hoàn thành"

            elif schedule.class_date == today:
                if current_time < schedule.start_time:
                    display_status = "Sắp diễn ra"
                elif current_time < schedule.end_time:
                    display_status = "Đang diễn ra"
                else:
                    display_status = "Đã hoàn thành"

            else:
                display_status = "Sắp diễn ra"

            # Lưu trạng thái hiển thị bằng thuộc tính riêng
            schedule.__dict__["dashboard_status"] = display_status

    total_classes = len(class_list)

        # Số học viên duy nhất
    total_students = (
            filtered_enrollments
            .values("student_id")
            .distinct()
            .count()
        )

    # Tổng lượt ghi danh
    total_enrollments = (
        filtered_enrollments
        .values("id")
        .distinct()
        .count()
    )

    # ======================================================
    # 10. THỐNG KÊ SĨ SỐ LỚP
    # ======================================================

    classes_ready = 0
    classes_full = 0
    classes_not_ready = 0

    for class_group in class_list:

        student_count = class_group.paid_student_count

        min_students = class_group.min_students
        max_students = class_group.max_students

        if student_count >= min_students:
            classes_ready += 1
        else:
            classes_not_ready += 1

        if student_count >= max_students:
            classes_full += 1

    # ======================================================
    # 11. LỊCH HỌC SẮP TỚI
    # ======================================================

    today = timezone.localdate()

    current_time = timezone.localtime().time()

    upcoming_schedules = (
        Schedule.objects
        .filter(
            class_group__teacher=teacher,
            class_group__is_active=True,
            status=Schedule.Status.SCHEDULED,
            class_date__isnull=False,
        )
        .filter(
            Q(
                class_date__gt=today
            )
            |
            Q(
                class_date=today,
                end_time__gt=current_time,
            )
        )
        .select_related(
            "class_group",
            "class_group__course",
            "teacher",
        )
        .order_by(
            "class_date",
            "start_time",
            "id",
        )
    )

    # Lọc lịch theo khóa học
    if course_id:

        if course_id.isdigit():

            upcoming_schedules = (
                upcoming_schedules.filter(
                    class_group__course_id=int(course_id)
                )
            )

        else:

            upcoming_schedules = (
                upcoming_schedules.none()
            )

    # Lọc lịch theo học viên
    if student_id:

        if student_id.isdigit():

            upcoming_schedules = (
                upcoming_schedules.filter(
                    class_group__enrollments__student_id=int(student_id),
                    class_group__enrollments__payment__status=Payment.Status.PAID,
                )
                .distinct()
            )

        else:

            upcoming_schedules = (
                upcoming_schedules.none()
            )

    total_upcoming_schedules = (
        upcoming_schedules.count()
    )

    # Chỉ hiển thị 10 buổi gần nhất
    upcoming_schedules = upcoming_schedules[:10]

    # ======================================================
    # 12. HỌC VIÊN ĐÃ THANH TOÁN NHƯNG CHƯA PHÂN LỚP
    # ======================================================

    unassigned_students = (
        Enrollment.objects
        .filter(
            course__teacher=teacher,
            class_group__isnull=True,
            payment__status=Payment.Status.PAID,
        )
        .select_related(
            "student",
            "course",
        )
        .order_by("-enrolled_at")
    )

    total_unassigned_students = (
        unassigned_students.count()
    )

    # ======================================================
    # 13. DỮ LIỆU TRUYỀN SANG TEMPLATE
    # ======================================================

    context = {

        # Danh sách lớp
        "classes": class_list,

        # Danh sách khóa học
        "courses": courses,

        # Danh sách học viên
        "students": students,

        # Danh sách đăng ký
        "filtered_enrollments": filtered_enrollments,

        # Bộ lọc
        "course_id": course_id,
        "student_id": student_id,

        # Thống kê tổng quan
        "total_classes": total_classes,
        "total_students": total_students,
        "total_enrollments": total_enrollments,

        # Thống kê sĩ số
        "classes_ready": classes_ready,
        "classes_full": classes_full,
        "classes_not_ready": classes_not_ready,

        # Thời khóa biểu sắp tới
        "upcoming_schedules": upcoming_schedules,
        "total_upcoming_schedules": total_upcoming_schedules,

        # Học viên chưa phân lớp
        "unassigned_students": unassigned_students,
        "total_unassigned_students": total_unassigned_students,
    }

    # ======================================================
    # 14. HIỂN THỊ DASHBOARD
    # ======================================================

    return render(
        request,
        "accounts/teacher_dashboard.html",
        context,
    )
