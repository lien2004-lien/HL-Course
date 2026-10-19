
from django.shortcuts import get_object_or_404, render

from .models import Course


def course_detail(request, course_id):

    course = get_object_or_404(
        Course.objects
        .select_related("teacher")
        .prefetch_related("roadmaps"),
        id=course_id,
        is_active=True,
    )

    roadmaps = course.roadmaps.all()

    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "roadmaps": roadmaps,
        },
    )
