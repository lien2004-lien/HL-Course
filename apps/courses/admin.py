import logging

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, F, Q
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


# ==========================================================
# 1. HÀM DÙNG CHUNG KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def get_open_classes():

    return (
        CourseClass.objects
        .filter(is_active=True)
        .annotate(
            paid_student_count=Count(
                "enrollments",
                filter=Q(
                    enrollments__payment__status="paid"
                ),
                distinct=True,
            )
        )
        .filter(
            paid_student_count__gte=F("min_students")
        )
        .select_related("course", "teacher")
        .order_by("course__title", "name", "id")
    )


# ==========================================================
# 2. LỘ TRÌNH ĐÀO TẠO TRONG KHÓA HỌC
# ==========================================================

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


# ==========================================================
# 3. QUẢN LÝ KHÓA HỌC
# ==========================================================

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

    # ======================================================
    # HIỂN THỊ ẢNH KHÓA HỌC
    # ======================================================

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

    # ======================================================
    # HIỂN THỊ HỌC PHÍ
    # ======================================================

    @admin.display(
        description="Học phí",
        ordering="price",
    )
    def price_display(self, obj):

        amount = f"{int(obj.price):,}".replace(",", ".")

        return f"{amount} vnđ"

    # ======================================================
    # HIỂN THỊ GIẢNG VIÊN
    # ======================================================

    @admin.display(description="Giảng viên")
    def teacher_display(self, obj):

        if not obj.teacher:
            return "Chưa phân công"

        teacher = obj.teacher

        full_name = teacher.get_full_name().strip()

        return full_name or teacher.username


# ==========================================================
# 4. QUẢN LÝ LỘ TRÌNH ĐÀO TẠO
# ==========================================================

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


# ==========================================================
# 5. BỘ LỌC TRẠNG THÁI LỚP HỌC
# ==========================================================

class ClassStatusFilter(admin.SimpleListFilter):

    title = "Trạng thái lớp"

    parameter_name = "class_status"

    def lookups(self, request, model_admin):

        return (
            ("waiting", "Chờ đủ sĩ số"),
            ("open", "Đang hoạt động"),
            ("full", "Đã đủ sĩ số tối đa"),
            ("closed", "Đã đóng lớp"),
        )

    def queryset(self, request, queryset):

        status = self.value()

        # Lớp đang chờ đủ sĩ số.

        if status == "waiting":

            return queryset.filter(
                is_active=True,
                paid_student_count__lt=F(
                    "min_students"
                ),
            )

        # Lớp đã mở và vẫn còn chỗ trống.

        if status == "open":

            return queryset.filter(
                is_active=True,
                paid_student_count__gte=F(
                    "min_students"
                ),
                paid_student_count__lt=F(
                    "max_students"
                ),
            )

        # Lớp đã đủ sĩ số tối đa.

        if status == "full":

            return queryset.filter(
                is_active=True,
                paid_student_count__gte=F(
                    "max_students"
                ),
            )

        # Lớp đã bị Admin đóng.

        if status == "closed":

            return queryset.filter(
                is_active=False
            )

        return queryset


# ==========================================================
# 6. QUẢN LÝ LỚP HỌC
# ==========================================================

@admin.register(CourseClass)
class CourseClassAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "course",
        "teacher_display",
        "student_count_display",
        "min_students",
        "students_needed_display",
        "class_status",
        "is_active",
    )

    list_filter = (
        ClassStatusFilter,
        "course",
        "teacher",
        "is_active",
    )

    search_fields = (
        "name",
        "course__title",
        "teacher__username",
        "teacher__first_name",
        "teacher__last_name",
        "teacher__email",
    )

    list_select_related = (
        "course",
        "teacher",
    )

    ordering = (
        "course__title",
        "name",
        "id",
    )

    list_per_page = 20

    # ======================================================
    # THÔNG TIN CHI TIẾT LỚP HỌC
    # ======================================================

    readonly_fields = (
        "student_count_display",
        "students_needed_display",
        "class_status",
        "created_at",
    )

    fieldsets = (
        (
            "Thông tin lớp học",
            {
                "fields": (
                    "name",
                    "course",
                    "teacher",
                ),
            },
        ),
        (
            "Quy định sĩ số",
            {
                "fields": (
                    "min_students",
                    "max_students",
                    "student_count_display",
                    "students_needed_display",
                ),

                "description": (
                    "Lớp chỉ được tổ chức giảng dạy "
                    "khi số học viên đã thanh toán "
                    "đạt sĩ số tối thiểu."
                ),
            },
        ),
        (
            "Trạng thái lớp học",
            {
                "fields": (
                    "is_active",
                    "class_status",
                    "created_at",
                ),

                "description": (
                    "Tích ô đang hoạt động để cho phép "
                    "lớp tiếp nhận học viên. "
                    "Lớp chưa đủ sĩ số vẫn ở trạng thái "
                    "chờ mở lớp. Bỏ tích để đóng lớp."
                ),
            },
        ),
    )

    # ======================================================
    # TÍNH SĨ SỐ TRỰC TIẾP TỪ DATABASE
    # ======================================================

    def get_queryset(self, request):

        queryset = super().get_queryset(request)

        return queryset.annotate(
            paid_student_count=Count(
                "enrollments",
                filter=Q(
                    enrollments__payment__status="paid"
                ),
                distinct=True,
            )
        )

    def get_student_count(self, obj):

        if not obj or not obj.pk:
            return 0

        if hasattr(obj, "paid_student_count"):
            return obj.paid_student_count

        return obj.student_count

    # ======================================================
    # HIỂN THỊ HỌ TÊN GIẢNG VIÊN
    # ======================================================

    @admin.display(description="Giảng viên")
    def teacher_display(self, obj):

        if not obj.teacher:
            return "Chưa phân công"

        return (
            obj.teacher.get_full_name().strip()
            or obj.teacher.username
        )

    # ======================================================
    # HIỂN THỊ SĨ SỐ HIỆN TẠI / SĨ SỐ TỐI ĐA
    # ======================================================

    @admin.display(
        description="Sĩ số hiện tại",
        ordering="paid_student_count",
    )
    def student_count_display(self, obj):

        if not obj or not obj.pk:
            return "0"

        count = self.get_student_count(obj)

        maximum = obj.max_students

        if not obj.is_active:

            color = "#64748b"

        elif count < obj.min_students:

            color = "#b45309"

        else:

            color = "#15803d"

        return format_html(
            '<strong style="color:{};'
            'font-size:14px;">{}/{}</strong>',
            color,
            count,
            maximum,
        )

    # ======================================================
    # HIỂN THỊ SỐ HỌC VIÊN CÒN THIẾU
    # ======================================================

    @admin.display(description="Cần thêm")
    def students_needed_display(self, obj):

        if not obj or not obj.pk:
            return "—"

        if not obj.is_active:
            return "—"

        count = self.get_student_count(obj)

        needed = max(
            0,
            obj.min_students - count
        )

        if needed == 0:

            return format_html(
                '<span style="color:#15803d;'
                'font-weight:600;">{}</span>',
                "Đủ sĩ số",
            )

        return format_html(
            '<span style="color:#b45309;'
            'font-weight:600;">{} học viên</span>',
            needed,
        )

    # ======================================================
    # HIỂN THỊ TRẠNG THÁI LỚP HỌC
    # ======================================================

    @admin.display(description="Trạng thái lớp")
    def class_status(self, obj):

        if not obj or not obj.pk:
            return "Chưa tạo lớp"

        count = self.get_student_count(obj)

        # Ưu tiên kiểm tra lớp đã đóng.

        if not obj.is_active:

            return format_html(
                '<span style="display:inline-block;'
                'padding:5px 9px;'
                'border-radius:6px;'
                'background:#f1f5f9;'
                'color:#64748b;'
                'font-weight:600;">{}</span>',
                "Đã đóng lớp",
            )

        # Lớp chưa đủ sĩ số tối thiểu.

        if count < obj.min_students:

            return format_html(
                '<span style="display:inline-block;'
                'padding:5px 9px;'
                'border-radius:6px;'
                'background:#fef3c7;'
                'color:#92400e;'
                'font-weight:600;">{}</span>',
                "Chờ đủ sĩ số",
            )

        # Lớp đã đủ sĩ số tối đa.

        if count >= obj.max_students:

            return format_html(
                '<span style="display:inline-block;'
                'padding:5px 9px;'
                'border-radius:6px;'
                'background:#dbeafe;'
                'color:#1d4ed8;'
                'font-weight:600;">{}</span>',
                "Đã đủ sĩ số tối đa",
            )

        # Lớp đã đủ sĩ số và đang hoạt động.

        return format_html(
            '<span style="display:inline-block;'
            'padding:5px 9px;'
            'border-radius:6px;'
            'background:#dcfce7;'
            'color:#166534;'
            'font-weight:600;">{}</span>',
            "Đang hoạt động",
        )


# ==========================================================
# 7. QUẢN LÝ LỊCH HỌC
# ==========================================================

@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):

    change_list_template = (
        "admin/courses/schedule/change_list.html"
    )

    list_display = (
        "class_date",
        "title",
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
        "class_group__course",
        "teacher",
    )

    ordering = (
        "-class_date",
        "start_time",
    )

    list_per_page = 20

    # ======================================================
    # CHỈ CHO CHỌN LỚP ĐÃ MỞ KHI TẠO LỊCH
    # ======================================================

    def get_form(
        self,
        request,
        obj=None,
        change=False,
        **kwargs
    ):

        form = super().get_form(
            request,
            obj,
            change=change,
            **kwargs
        )

        if "class_group" in form.base_fields:

            allowed_ids = (
                get_open_classes()
                .order_by()
                .values_list("pk", flat=True)
            )

            # Khi sửa lịch cũ, vẫn giữ lớp hiện tại
            # để Admin có thể chỉnh sửa hoặc hủy lịch.

            if obj and obj.class_group_id:

                queryset = CourseClass.objects.filter(
                    Q(pk__in=allowed_ids)
                    |
                    Q(pk=obj.class_group_id)
                )

            else:

                queryset = CourseClass.objects.filter(
                    pk__in=allowed_ids
                )

            form.base_fields[
                "class_group"
            ].queryset = (
                queryset
                .select_related("course", "teacher")
                .order_by(
                    "course__title",
                    "name",
                    "id"
                )
            )

            form.base_fields[
                "class_group"
            ].help_text = (
                "Chỉ được tạo lịch mới cho lớp "
                "đã đủ sĩ số tối thiểu."
            )

        return form

    # ======================================================
    # URL TẠO LỊCH ĐỊNH KỲ TRONG ADMIN
    # ======================================================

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

    # ======================================================
    # FORM TẠO LỊCH HỌC ĐỊNH KỲ
    # ======================================================

    def get_recurring_form(self, data=None):

        form = RecurringScheduleForm(data)

        # Chỉ lấy những lớp đã đủ sĩ số mở lớp.

        if "class_group" in form.fields:

            form.fields[
                "class_group"
            ].queryset = get_open_classes()

            form.fields[
                "class_group"
            ].help_text = (
                "Chỉ hiển thị những lớp đã đủ "
                "sĩ số tối thiểu và chưa bị đóng."
            )

        return form

    # ======================================================
    # TRANG TẠO LỊCH ĐỊNH KỲ
    # ======================================================

    def recurring_view(self, request):

        # --------------------------------------------------
        # KIỂM TRA QUYỀN ADMIN
        # --------------------------------------------------

        if not self.has_add_permission(request):

            raise PermissionDenied(
                "Bạn không có quyền tạo lịch học."
            )

        # --------------------------------------------------
        # XỬ LÝ FORM KHI GỬI POST
        # --------------------------------------------------

        if request.method == "POST":

            form = self.get_recurring_form(
                request.POST
            )

            if form.is_valid():

                data = form.cleaned_data

                class_group = data["class_group"]

                # ------------------------------------------
                # KIỂM TRA LẠI ĐIỀU KIỆN MỞ LỚP
                # ------------------------------------------

                if not class_group.is_active:

                    form.add_error(
                        "class_group",
                        (
                            "Lớp học đã đóng. "
                            "Không thể tạo lịch học."
                        ),
                    )

                elif not class_group.is_open:

                    form.add_error(
                        "class_group",
                        (
                            f"Lớp hiện có "
                            f"{class_group.student_count}/"
                            f"{class_group.min_students} "
                            f"học viên đã thanh toán. "
                            f"Chưa đủ sĩ số mở lớp."
                        ),
                    )

                else:

                    # --------------------------------------
                    # GỌI SERVICE TẠO LỊCH ĐỊNH KỲ
                    # --------------------------------------

                    try:

                        created = create_recurring_schedules(
                            class_group=class_group,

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

                    # --------------------------------------
                    # XỬ LÝ LỖI NGHIỆP VỤ
                    # --------------------------------------

                    except ValidationError as exc:

                        # Chuyển lỗi thành danh sách thông báo
                        # để tránh lỗi khi ValidationError
                        # chứa tên trường của model Schedule.

                        form.add_error(
                            None,
                            " ".join(exc.messages),
                        )

                    # --------------------------------------
                    # XỬ LÝ LỖI HỆ THỐNG
                    # --------------------------------------

                    except Exception:

                        logger.exception(
                            "Lỗi khi tạo lịch học định kỳ"
                        )

                        form.add_error(
                            None,
                            (
                                "Không thể tạo lịch học. "
                                "Vui lòng kiểm tra lại thông tin "
                                "hoặc kiểm tra log máy chủ."
                            ),
                        )

                    # --------------------------------------
                    # TẠO LỊCH THÀNH CÔNG
                    # --------------------------------------

                    else:

                        messages.success(
                            request,
                            (
                                f"Đã tạo {len(created)} "
                                "buổi học định kỳ thành công."
                            ),
                        )

                        return redirect(
                            reverse(
                                "admin:courses_schedule_changelist"
                            )
                        )

        # --------------------------------------------------
        # HIỂN THỊ FORM KHI TRUY CẬP GET
        # --------------------------------------------------

        else:

            form = self.get_recurring_form()

        # --------------------------------------------------
        # THÔNG TIN HIỂN THỊ GIAO DIỆN
        # --------------------------------------------------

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

        return render(
            request,
            "admin/courses/schedule/recurring.html",
            context,
        )


# ==========================================================
# 8. CẤU HÌNH GIAO DIỆN DJANGO ADMIN
# ==========================================================

admin.site.site_header = (
    "HL Course - Quản trị hệ thống"
)

admin.site.site_title = (
    "HL Course Admin"
)

admin.site.index_title = (
    "Quản lý hệ thống đào tạo HL Course"
)