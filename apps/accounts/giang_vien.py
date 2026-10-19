from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


@login_required
def teacher_dashboard(request):

    if request.user.role != "teacher":
        return redirect("home")

    classes = (
        CourseClass.objects
        .filter(
            teacher=request.user,
            is_active=True,
        )
        .select_related("course")
        .prefetch_related("schedules")
        .order_by("course__title", "name")
    )

    courses = Course.objects.filter(
        teacher=request.user,
        is_active=True,
    ).order_by("title")

    students = User.objects.filter(
        role="student",
        enrollments__course__teacher=request.user,
    ).distinct().order_by("username")

    course_id = request.GET.get("course_id")
    student_id = request.GET.get("student_id")

    filtered_enrollments = Enrollment.objects.filter(
        course__teacher=request.user,
        payment__status=Payment.Status.PAID,
    ).select_related(
        "student",
        "course",
        "class_group",
    ).order_by("-enrolled_at")

    if course_id:
        filtered_enrollments = filtered_enrollments.filter(course_id=course_id)
        classes = classes.filter(course_id=course_id)

    if student_id:
        filtered_enrollments = filtered_enrollments.filter(student_id=student_id)
        classes = classes.filter(
            enrollments__student_id=student_id,
            enrollments__payment__status=Payment.Status.PAID,
        ).distinct()

    total_classes = classes.count()

    if course_id or student_id:
        total_students = filtered_enrollments.count()
    else:
        total_students = sum(
            class_group.enrollments.filter(
                payment__status=Payment.Status.PAID
            ).count()
            for class_group in classes
        )

    return render(
        request,
        "accounts/teacher_dashboard.html",
        {
            "classes": classes,
            "courses": courses,
            "students": students,
            "filtered_enrollments": filtered_enrollments,
            "course_id": course_id,
            "student_id": student_id,
            "total_classes": total_classes,
            "total_students": total_students,
        },
    )