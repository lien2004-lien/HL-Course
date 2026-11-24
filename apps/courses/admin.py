
import logging
import time
import traceback

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.html import format_html

from .models import (
    Course,
    CourseClass,
    Schedule,
    CourseRoadmap,
)

from .forms import RecurringScheduleForm
from .schedule_services import create_recurring_schedules


logger = logging.getLogger(__name__)


# ==========================================
# 1. LỘ TRÌNH ĐÀO TẠO TRONG KHÓA HỌC
# ==========================================

class CourseRoadmapInline(admin.StackedInline):

    model = CourseRoadmap

    extra = 1

    fields = (
        "order",
        "title",
        "description",
        "detailed_content",
    )

    ordering = ("order",)

    verbose_name = "Giai đoạn đào tạo"
    verbose_name_plural = "Lộ trình đào tạo"


# ==========================================
# 2. QUẢN LÝ KHÓA HỌC
# ==========================================

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):

    list_display = (
        "course_image_display",
        "title",
        "price_display",
        "teacher_display",
        "is_active",
    )

    list_filter = (
        "is_active",
        "teacher",
    )

    search_fields = (
        "title",
        "description",
    )

    fields = (
        "title",
        "description",
        "image",
        "price",
        "teacher",
        "is_active",
    )

    inlines = [
        CourseRoadmapInline,
    ]

    list_select_related = ("teacher",)

    @admin.display(description="Ảnh khóa học")
    def course_image_display(self, obj):

        if not obj.image:
            return "Chưa có ảnh"

        return format_html(
            '<img src="{}" '
            'style="width:90px;height:60px;'
            'object-fit:cover;border-radius:8px;" '
            'alt="Ảnh khóa học">',
            obj.image.url,
        )

    @admin.display(
        description="Học phí",
        ordering="price",
    )
    def price_display(self, obj):

        amount = f"{int(obj.price):,}".replace(",", ".")

        return f"{amount} vnđ"

    @admin.display(description="Giảng viên")
    def teacher_display(self, obj):

        if not obj.teacher:
            return "Chưa phân công"

        teacher = obj.teacher

        full_name = teacher.get_full_name().strip()

        return full_name or teacher.username


# ==========================================
# 3. QUẢN LÝ LỘ TRÌNH ĐÀO TẠO
# ==========================================

@admin.register(CourseRoadmap)
class CourseRoadmapAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "course",
        "order",
    )

    list_filter = (
        "course",
    )

    search_fields = (
        "title",
        "description",
        "detailed_content",
        "course__title",
    )

    list_editable = (
        "order",
    )

    ordering = (
        "course",
        "order",
    )

    fieldsets = (
        (
            "Thông tin giai đoạn",
            {
                "fields": (
                    "course",
                    "title",
                    "order",
                ),
            },
        ),
        (
            "Lộ trình cơ bản - Công khai",
            {
                "fields": (
                    "description",
                ),
                "description": (
                    "Nội dung giới thiệu công khai "
                    "dành cho tất cả khách truy cập "
                    "và học viên chưa thanh toán."
                ),
            },
        ),
        (
            "Lộ trình chi tiết - Có phân quyền",
            {
                "fields": (
                    "detailed_content",
                ),
                "description": (
                    "Nội dung học tập chi tiết "
                    "chỉ dành cho học viên đã "
                    "thanh toán thành công và "
                    "người quản trị."
                ),
            },
        ),
    )


# ==========================================
# 4. QUẢN LÝ LỚP HỌC
# ==========================================

@admin.register(CourseClass)
class CourseClassAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "course",
        "teacher",
        "student_count_display",
        "max_students",
        "class_status",
        "is_active",
    )

    list_filter = (
        "course",
        "teacher",
        "is_active",
    )

    search_fields = (
        "name",
        "course__title",
        "teacher__username",
    )

    @admin.display(description="Sĩ số")
    def student_count_display(self, obj):

        return obj.student_count

    @admin.display(description="Trạng thái lớp")
    def class_status(self, obj):

        count = obj.student_count

        if count >= obj.max_students:
            return "Đã đầy"

        if count >= obj.min_students:
            return "Đủ điều kiện mở lớp"

        return "Chưa đủ học viên"


# ==========================================
# 5. QUẢN LÝ LỊCH HỌC
# ==========================================

@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):

    change_list_template = (
        "admin/courses/schedule/change_list.html"
    )

    list_display = (
        "class_date",
        "class_group",
        "teacher",
        "day_of_week",
        "start_time",
        "end_time",
        "delivery_mode",
        "location",
        "status",
    )

    list_filter = (
        "class_date",
        "class_group",
        "day_of_week",
        "teacher",
        "delivery_mode",
        "status",
    )

    search_fields = (
        "class_group__name",
        "class_group__course__title",
        "teacher__username",
        "title",
        "location",
    )

    list_select_related = (
        "class_group",
        "teacher",
    )

    ordering = (
        "-class_date",
        "start_time",
    )

    # ======================================
    # URL TẠO LỊCH ĐỊNH KỲ TRONG ADMIN
    # ======================================

    def get_urls(self):

        custom_urls = [
            path(
                "recurring/",
                self.admin_site.admin_view(
                    self.recurring_view
                ),
                name="courses_schedule_recurring",
            ),
        ]

        return custom_urls + super().get_urls()

    # ======================================
    # TRANG TẠO LỊCH ĐỊNH KỲ
    # ======================================

    def recurring_view(self, request):

        # ----------------------------------
        # KIỂM TRA QUYỀN
        # ----------------------------------

        if not self.has_add_permission(request):

            raise PermissionDenied(
                "Bạn không có quyền tạo lịch học."
            )

        # ----------------------------------
        # DEBUG: BẮT ĐẦU REQUEST
        # ----------------------------------

        print(
            "\n========== RECURRING SCHEDULE ==========",
            flush=True,
        )

        print(
            f"DEBUG 1: Request method = {request.method}",
            flush=True,
        )

        request_started = time.monotonic()

        # ----------------------------------
        # XỬ LÝ FORM
        # ----------------------------------

        if request.method == "POST":

            print(
                "DEBUG 2: Đã nhận POST, khởi tạo form",
                flush=True,
            )

            form = RecurringScheduleForm(
                request.POST
            )

            print(
                "DEBUG 3: Bắt đầu kiểm tra form",
                flush=True,
            )

            form_is_valid = form.is_valid()

            print(
                "DEBUG 4: Kết quả form.is_valid() = "
                f"{form_is_valid}",
                flush=True,
            )

            if form_is_valid:

                data = form.cleaned_data

                print(
                    "DEBUG 5: Form hợp lệ",
                    flush=True,
                )

                print(
                    "DEBUG 6: Thông tin tạo lịch:",
                    flush=True,
                )

                print(
                    f"  Lớp ID: {data['class_group'].pk}",
                    flush=True,
                )

                print(
                    f"  Giảng viên ID: {data['teacher'].pk}",
                    flush=True,
                )

                print(
                    f"  Ngày bắt đầu: {data['start_date']}",
                    flush=True,
                )

                print(
                    f"  Ngày kết thúc: {data['end_date']}",
                    flush=True,
                )

                print(
                    f"  Các thứ học: {data['weekdays']}",
                    flush=True,
                )

                print(
                    f"  Giờ bắt đầu: {data['start_time']}",
                    flush=True,
                )

                print(
                    f"  Giờ kết thúc: {data['end_time']}",
                    flush=True,
                )

                # --------------------------
                # GỌI SERVICE TẠO LỊCH
                # --------------------------

                try:

                    print(
                        "DEBUG 7: BẮT ĐẦU "
                        "create_recurring_schedules()",
                        flush=True,
                    )

                    service_started = time.monotonic()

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

                    service_elapsed = (
                        time.monotonic() - service_started
                    )

                    print(
                        "DEBUG 8: ĐÃ HOÀN THÀNH "
                        "create_recurring_schedules()",
                        flush=True,
                    )

                    print(
                        f"DEBUG 9: Thời gian xử lý: "
                        f"{service_elapsed:.2f} giây",
                        flush=True,
                    )

                    print(
                        f"DEBUG 10: Số buổi đã tạo: "
                        f"{len(created)}",
                        flush=True,
                    )

                except ValidationError as exc:

                    print(
                        "DEBUG ERROR: ValidationError",
                        flush=True,
                    )

                    traceback.print_exc()

                    form.add_error(
                        None,
                        exc,
                    )

                except Exception as exc:

                    print(
                        "DEBUG ERROR: "
                        f"{type(exc).__name__}: {exc}",
                        flush=True,
                    )

                    traceback.print_exc()

                    logger.exception(
                        "Lỗi khi tạo lịch học định kỳ"
                    )

                    form.add_error(
                        None,
                        "Không thể tạo lịch học: "
                        f"{exc}",
                    )

                else:

                    messages.success(
                        request,
                        (
                            f"Đã tạo {len(created)} "
                            "buổi học định kỳ thành công."
                        ),
                    )

                    print(
                        "DEBUG 11: Chuyển về "
                        "danh sách lịch học",
                        flush=True,
                    )

                    return redirect(
                        reverse(
                            "admin:courses_schedule_changelist"
                        )
                    )

            else:

                print(
                    "DEBUG FORM ERRORS:",
                    form.errors.as_json(),
                    flush=True,
                )

        else:

            form = RecurringScheduleForm()

            print(
                "DEBUG: Đã tạo form GET",
                flush=True,
            )

        # ----------------------------------
        # RENDER GIAO DIỆN ADMIN
        # ----------------------------------

        print(
            "DEBUG 12: Chuẩn bị render giao diện",
            flush=True,
        )

        context = {
            **self.admin_site.each_context(request),
            "title": "Tạo lịch học định kỳ",
            "form": form,
            "opts": self.model._meta,
            "has_view_permission": (
                self.has_view_permission(request)
            ),
            "has_change_permission": (
                self.has_change_permission(request)
            ),
            "has_add_permission": (
                self.has_add_permission(request)
            ),
            "has_delete_permission": (
                self.has_delete_permission(request)
            ),
        }

        response = render(
            request,
            "admin/courses/schedule/recurring.html",
            context,
        )

        total_elapsed = (
            time.monotonic() - request_started
        )

        print(
            f"DEBUG 13: Hoàn thành request "
            f"trong {total_elapsed:.2f} giây",
            flush=True,
        )

        return response


# ==========================================
# 6. CẤU HÌNH GIAO DIỆN DJANGO ADMIN
# ==========================================

admin.site.site_header = (
    "HL Course - Quản trị hệ thống"
)

admin.site.site_title = (
    "HL Course Admin"
)

admin.site.index_title = (
    "Quản lý hệ thống đào tạo HL Course"
)
