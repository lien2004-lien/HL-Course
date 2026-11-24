
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.shortcuts import render

from apps.accounts.models import User
from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment


# ==========================================
# 1. KIỂM TRA QUYỀN ADMIN
# ==========================================

def check_admin(user):
    if not (
        user.is_superuser
        or getattr(user, "role", "") == "admin"
    ):
        raise PermissionDenied(
            "Bạn không có quyền xem báo cáo thống kê."
        )


# ==========================================
# 2. BÁO CÁO TỔNG QUAN
# ==========================================

@login_required
def admin_statistics(request):
    check_admin(request.user)

    context = {
        "total_students": User.objects.filter(
            role="student"
        ).count(),

        "total_teachers": User.objects.filter(
            role="teacher"
        ).count(),

        "total_courses": Course.objects.count(),

        "active_courses": Course.objects.filter(
            is_active=True
        ).count(),

        "total_classes": CourseClass.objects.count(),

        "active_classes": CourseClass.objects.filter(
            is_active=True
        ).count(),

        "total_enrollments": Enrollment.objects.count(),

        "paid_count": Payment.objects.filter(
            status=Payment.Status.PAID
        ).count(),

        "pending_count": Payment.objects.filter(
            status=Payment.Status.PENDING
        ).count(),
    }

    # Cung cấp context Django Admin để giữ sidebar trên trang báo cáo.
    context.update(admin.site.each_context(request))

    return render(
        request,
        "courses/admin_statistics.html",
        context,
    )


# ==========================================
# 3. BÁO CÁO DOANH THU
# ==========================================

@login_required
def admin_revenue_statistics(request):
    check_admin(request.user)

    paid_payments = Payment.objects.filter(
        status=Payment.Status.PAID
    )

    pending_payments = Payment.objects.filter(
        status=Payment.Status.PENDING
    )

    total_revenue = paid_payments.aggregate(
        total=Sum("amount")
    )["total"] or 0

    revenue_by_course = (
        paid_payments
        .values("course_id", "course__title")
        .annotate(
            total_revenue=Sum("amount"),
            total_payments=Count("id"),
        )
        .order_by("-total_revenue")
    )

    recent_payments = (
        Payment.objects
        .select_related("student", "course")
        .order_by("-created_at")[:10]
    )

    context = {
        "total_revenue": total_revenue,
        "paid_count": paid_payments.count(),
        "pending_count": pending_payments.count(),
        "revenue_by_course": revenue_by_course,
        "recent_payments": recent_payments,
    }

    # Cung cấp context Django Admin để giữ sidebar trên trang báo cáo.
    context.update(admin.site.each_context(request))

    return render(
        request,
        "courses/admin_revenue_statistics.html",
        context,
    )


# ==========================================
# 4. BÁO CÁO KHÓA HỌC
# ==========================================

@login_required
def admin_course_statistics(request):
    check_admin(request.user)

    courses = list(
        Course.objects
        .select_related("teacher")
        .order_by("title")
    )

    enrollment_counts = dict(
        Enrollment.objects
        .values("course_id")
        .annotate(total=Count("id"))
        .values_list("course_id", "total")
    )

    paid_counts = dict(
        Enrollment.objects
        .filter(
            payment__status=Payment.Status.PAID
        )
        .values("course_id")
        .annotate(
            total=Count("id", distinct=True)
        )
        .values_list("course_id", "total")
    )

    class_counts = dict(
        CourseClass.objects
        .values("course_id")
        .annotate(total=Count("id"))
        .values_list("course_id", "total")
    )

    course_statistics = []

    for course in courses:
        course_statistics.append({
            "id": course.id,
            "title": course.title,
            "teacher": course.teacher,
            "price": course.price,
            "is_active": course.is_active,
            "total_registered": enrollment_counts.get(
                course.id, 0
            ),
            "paid_students": paid_counts.get(
                course.id, 0
            ),
            "total_classes": class_counts.get(
                course.id, 0
            ),
        })

    context = {
        "total_courses": len(courses),
        "active_courses": sum(
            1 for course in courses if course.is_active
        ),
        "total_classes": CourseClass.objects.count(),
        "course_statistics": course_statistics,
    }

    # Cung cấp context Django Admin để giữ sidebar trên trang báo cáo.
    context.update(admin.site.each_context(request))

    return render(
        request,
        "courses/admin_course_statistics.html",
        context,
    )
