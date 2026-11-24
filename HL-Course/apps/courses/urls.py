from django.urls import path

from .bao_cao_thong_ke import admin_statistics
from .danh_sach_khoa_hoc import course_list
from .chi_tiet_khoa_hoc import course_detail
from .dang_ky_khoa_hoc import enroll_course
from .quan_ly_thoi_khoa_bieu import (
    admin_schedule_cancel,
    admin_schedule_create,
    admin_schedule_create_recurring,
    admin_schedule_edit,
    admin_schedule_list,
    schedule_detail,
    student_schedule_list,
    teacher_schedule_list,
)
from .bao_cao_thong_ke import (
    admin_statistics,
    admin_revenue_statistics,
    admin_course_statistics,
)


app_name = "courses"


urlpatterns = [
    path("", course_list, name="course_list"),
    path("<int:course_id>/", course_detail, name="course_detail"),
    path(
        "<int:course_id>/enroll/",
        enroll_course,
        name="enroll_course",
    ),
    path(
        "admin/schedules/",
        admin_schedule_list,
        name="admin_schedule_list",
    ),
    path(
        "admin/schedules/new/",
        admin_schedule_create,
        name="admin_schedule_create",
    ),
    path(
        "admin/schedules/recurring/",
        admin_schedule_create_recurring,
        name="admin_schedule_create_recurring",
    ),
    path(
        "admin/schedules/<int:schedule_id>/edit/",
        admin_schedule_edit,
        name="admin_schedule_edit",
    ),
    path(
        "admin/schedules/<int:schedule_id>/cancel/",
        admin_schedule_cancel,
        name="admin_schedule_cancel",
    ),
    path(
        "teacher/schedules/",
        teacher_schedule_list,
        name="teacher_schedule_list",
    ),
    path(
        "student/schedules/",
        student_schedule_list,
        name="student_schedule_list",
    ),
    path(
        "schedules/<int:schedule_id>/",
        schedule_detail,
        name="schedule_detail",
    ),

    path(
    "admin/statistics/",
    admin_statistics,
    name="admin_statistics",
),
path(
    "admin/statistics/revenue/",
    admin_revenue_statistics,
    name="admin_revenue_statistics",
),
path(
    "admin/statistics/courses/",
    admin_course_statistics,
    name="admin_course_statistics",
),
]