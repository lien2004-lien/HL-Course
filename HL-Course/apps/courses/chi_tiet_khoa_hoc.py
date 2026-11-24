
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from apps.enrollments.models import Enrollment
from apps.payments.models import Payment

from .models import Course


def course_detail(request, course_id):

    # ==========================================
    # 1. LẤY THÔNG TIN KHÓA HỌC
    # ==========================================

    course = get_object_or_404(
        Course.objects
        .select_related("teacher")
        .prefetch_related("roadmaps"),
        id=course_id,
        is_active=True,
    )

    # ==========================================
    # 2. KIỂM TRA QUYỀN XEM LỘ TRÌNH
    # ==========================================

    can_view_detailed_roadmap = False
    has_paid = False
    has_enrolled = False

    if request.user.is_authenticated:

        if (
            request.user.is_superuser
            or request.user.role == "admin"
        ):
            can_view_detailed_roadmap = True

        elif request.user.role == "student":

            enrollments = Enrollment.objects.filter(
                student=request.user,
                course=course,
            )

            has_enrolled = enrollments.exists()

            has_paid = enrollments.filter(
                Q(payment__status=Payment.Status.PAID)
                | Q(course__price=0)
            ).exists()

            can_view_detailed_roadmap = has_paid

    # ==========================================
    # 3. CHỈ TRẢ DỮ LIỆU ĐƯỢC PHÉP XEM
    # ==========================================

    if can_view_detailed_roadmap:
        roadmaps = course.roadmaps.all()
    else:
        roadmaps = course.roadmaps.only(
            "id",
            "course_id",
            "title",
            "description",
            "order",
        )

    # ==========================================
    # 4. HIỂN THỊ GIAO DIỆN
    # ==========================================

    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "roadmaps": roadmaps,
            "can_view_detailed_roadmap": can_view_detailed_roadmap,
            "has_enrolled": has_enrolled,
            "has_paid": has_paid,
        },
    )
