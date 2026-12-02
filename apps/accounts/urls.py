from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views

from .dang_ky import register_view
from .dang_nhap import login_view
from .dang_xuat import logout_view
from .hoc_vien import student_dashboard
from .giang_vien import teacher_legacy_dashboard

from .cong_giang_vien import (
    teacher_dashboard,
    teacher_courses,
    teacher_students,
    teacher_assignments,
    teacher_grading,
    teacher_timetable,
    teacher_attendance,
    teacher_notifications,
    teacher_statistics,
)

from .xuat_danh_sach_lop import export_class_students
from .gui_thoi_khoa_bieu import send_class_schedule
from .gui_thong_bao_lop import send_class_notification
from .lich_su_thong_bao import teacher_notification_history

from .trang_ca_nhan import teacher_profile

from .doi_mat_khau_giang_vien import teacher_change_password

from .quen_mat_khau_giang_vien import (
    TeacherForgotPasswordView,
    TeacherForgotPasswordDoneView,
    TeacherPasswordResetConfirmView,
    TeacherPasswordResetCompleteView,
)


app_name = "accounts"


urlpatterns = [

    # ==========================================
    # THIẾT LẬP MẬT KHẨU GIẢNG VIÊN QUA EMAIL
    # ==========================================

    path(
        "teacher/set-password/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/dat_mat_khau_thanh_cong.html",
        ),
        name="teacher_set_password_done",
    ),

    path(
        "teacher/set-password/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/dat_mat_khau_giang_vien.html",
            success_url=reverse_lazy(
                "accounts:teacher_set_password_done"
            ),
        ),
        name="teacher_set_password",
    ),

    # ==========================================
    # TRANG GIẢNG VIÊN CŨ
    # ==========================================

    path(
        "teacher/legacy/",
        teacher_legacy_dashboard,
        name="teacher_legacy_dashboard",
    ),

    # ==========================================
    # 9 TRANG CHỨC NĂNG GIẢNG VIÊN
    # ==========================================

    path(
        "teacher/",
        teacher_dashboard,
        name="teacher_dashboard",
    ),

    path(
        "teacher/courses/",
        teacher_courses,
        name="teacher_courses",
    ),

    path(
        "teacher/students/",
        teacher_students,
        name="teacher_students",
    ),

    path(
        "teacher/assignments/",
        teacher_assignments,
        name="teacher_assignments",
    ),

    path(
        "teacher/grading/",
        teacher_grading,
        name="teacher_grading",
    ),

    path(
        "teacher/timetable/",
        teacher_timetable,
        name="teacher_timetable",
    ),

    # ĐIỂM DANH HỌC VIÊN

    path(
        "teacher/attendance/",
        teacher_attendance,
        name="teacher_attendance",
    ),

    path(
        "teacher/notifications/",
        teacher_notifications,
        name="teacher_notifications",
    ),

    path(
        "teacher/statistics/",
        teacher_statistics,
        name="teacher_statistics",
    ),

    # ==========================================
    # ĐĂNG KÝ - ĐĂNG NHẬP - ĐĂNG XUẤT
    # ==========================================

    path(
        "register/",
        register_view,
        name="register",
    ),

    path(
        "login/",
        login_view,
        name="login",
    ),

    path(
        "logout/",
        logout_view,
        name="logout",
    ),

    # ==========================================
    # HỌC VIÊN
    # ==========================================

    path(
        "student/",
        student_dashboard,
        name="student_dashboard",
    ),

    # ==========================================
    # QUẢN LÝ LỚP HỌC
    # ==========================================

    path(
        "teacher/classes/<int:class_id>/export/",
        export_class_students,
        name="export_class_students",
    ),

    path(
        "teacher/classes/<int:class_id>/send-schedule/",
        send_class_schedule,
        name="send_class_schedule",
    ),

    path(
        "teacher/classes/<int:class_id>/send-notification/",
        send_class_notification,
        name="send_class_notification",
    ),

    path(
        "teacher/notification-history/",
        teacher_notification_history,
        name="teacher_notification_history",
    ),

    # ==========================================
    # TRANG CÁ NHÂN GIẢNG VIÊN
    # ==========================================

    path(
        "teacher/profile/",
        teacher_profile,
        name="teacher_profile",
    ),

    # ==========================================
    # ĐỔI MẬT KHẨU GIẢNG VIÊN
    # ==========================================

    path(
        "teacher/change-password/",
        teacher_change_password,
        name="teacher_change_password",
    ),

    # ==========================================
    # QUÊN MẬT KHẨU GIẢNG VIÊN
    # ==========================================

    path(
        "teacher/forgot-password/",
        TeacherForgotPasswordView.as_view(),
        name="teacher_forgot_password",
    ),

    path(
        "teacher/forgot-password/done/",
        TeacherForgotPasswordDoneView.as_view(),
        name="teacher_forgot_password_done",
    ),

    path(
        "teacher/reset-password/<uidb64>/<token>/",
        TeacherPasswordResetConfirmView.as_view(),
        name="teacher_password_reset_confirm",
    ),

    path(
        "teacher/reset-password/complete/",
        TeacherPasswordResetCompleteView.as_view(),
        name="teacher_password_reset_complete",
    ),

]