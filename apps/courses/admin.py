
from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Course,
    CourseClass,
    Schedule,
    CourseRoadmap,
)


# ==========================================
# LỘ TRÌNH ĐÀO TẠO TRONG KHÓA HỌC
# ==========================================

class CourseRoadmapInline(admin.TabularInline):

    model = CourseRoadmap
    extra = 1

    fields = (
        "order",
        "title",
        "description",
    )

    ordering = ("order",)


# ==========================================
# QUẢN LÝ KHÓA HỌC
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

    @admin.display(description="Học phí", ordering="price")
    def price_display(self, obj):

        amount = f"{int(obj.price):,}".replace(",", ".")

        return f"{amount} VNĐ"

    @admin.display(description="Giảng viên")
    def teacher_display(self, obj):

        if not obj.teacher:
            return "Chưa phân công"

        teacher = obj.teacher

        full_name = teacher.get_full_name().strip()

        return full_name or teacher.username


# ==========================================
# QUẢN LÝ LỘ TRÌNH ĐÀO TẠO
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
        "course__title",
    )

    list_editable = (
        "order",
    )

    ordering = (
        "course",
        "order",
    )


# ==========================================
# QUẢN LÝ LỚP HỌC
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
# QUẢN LÝ LỊCH HỌC
# ==========================================

@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):

    list_display = (
        "class_group",
        "day_of_week",
        "start_time",
        "end_time",
        "room",
    )

    list_filter = (
        "class_group",
        "day_of_week",
    )
