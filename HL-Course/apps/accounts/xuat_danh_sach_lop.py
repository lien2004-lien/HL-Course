import re
import unicodedata

from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

from apps.courses.models import CourseClass
from apps.payments.models import Payment


# ==========================================================
# HÀM XỬ LÝ TÊN FILE AN TOÀN
# ==========================================================

def safe_filename(value):

    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        char
        for char in value
        if not unicodedata.combining(char)
    )

    value = value.replace("đ", "d").replace("Đ", "D")

    value = re.sub(
        r"[^A-Za-z0-9]+",
        "_",
        value
    )

    return value.strip("_")


# ==========================================================
# XUẤT DANH SÁCH HỌC VIÊN THEO LỚP
# ==========================================================

@login_required
def export_class_students(request, class_id):

    # ======================================================
    # 1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != "teacher":

        raise PermissionDenied(
            "Chỉ giảng viên mới được xuất danh sách học viên."
        )

    teacher = request.user

    # ======================================================
    # 2. KIỂM TRA LỚP THUỘC GIẢNG VIÊN
    # ======================================================

    class_group = get_object_or_404(
        CourseClass.objects.select_related(
            "course",
            "teacher",
        ),
        id=class_id,
        teacher=teacher,
    )

    # ======================================================
    # 3. LẤY DANH SÁCH HỌC VIÊN ĐÃ THANH TOÁN
    # ======================================================

    enrollments = list(
        class_group.enrollments
        .filter(
            payment__status=Payment.Status.PAID
        )
        .select_related(
            "student"
        )
        .order_by(
            "student__last_name",
            "student__first_name",
            "student__id",
        )
    )

    total_students = len(enrollments)

    # ======================================================
    # 4. KHỞI TẠO FILE EXCEL
    # ======================================================

    workbook = Workbook()

    worksheet = workbook.active

    worksheet.title = "Danh sach hoc vien"

    # ======================================================
    # 5. ĐỊNH DẠNG CHUNG
    # ======================================================

    title_fill = PatternFill(
        fill_type="solid",
        fgColor="1E40AF",
    )

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="2563EB",
    )

    alternate_fill = PatternFill(
        fill_type="solid",
        fgColor="EFF6FF",
    )

    thin_border = Border(
        left=Side(style="thin", color="D1D5DB"),
        right=Side(style="thin", color="D1D5DB"),
        top=Side(style="thin", color="D1D5DB"),
        bottom=Side(style="thin", color="D1D5DB"),
    )

    # ======================================================
    # 6. TIÊU ĐỀ FILE EXCEL
    # ======================================================

    worksheet.merge_cells("A1:H1")

    title_cell = worksheet["A1"]

    title_cell.value = "HL COURSE - DANH SÁCH HỌC VIÊN"

    title_cell.font = Font(
        name="Arial",
        size=16,
        bold=True,
        color="FFFFFF",
    )

    title_cell.fill = title_fill

    title_cell.alignment = Alignment(
        horizontal="center",
        vertical="center",
    )

    worksheet.row_dimensions[1].height = 35

    # ======================================================
    # 7. THÔNG TIN KHÓA HỌC VÀ LỚP
    # ======================================================

    worksheet["A3"] = "Khóa học:"
    worksheet["B3"] = class_group.course.title

    worksheet["A4"] = "Lớp học:"
    worksheet["B4"] = class_group.name

    worksheet["A5"] = "Giảng viên:"
    worksheet["B5"] = (
        teacher.get_full_name()
        or teacher.email
    )

    worksheet["A6"] = "Sĩ số:"
    worksheet["B6"] = total_students

    for row in range(3, 7):

        worksheet[f"A{row}"].font = Font(
            bold=True,
            color="1E3A8A",
        )

        worksheet[f"B{row}"].alignment = Alignment(
            vertical="center",
        )

    # ======================================================
    # 8. TIÊU ĐỀ CÁC CỘT
    # ======================================================

    headers = [
        "STT",
        "Mã học viên",
        "Họ tên",
        "Gmail",
        "Khóa học",
        "Lớp học",
        "Ngày đăng ký",
        "Thanh toán",
    ]

    for column, header in enumerate(
        headers,
        start=1
    ):

        cell = worksheet.cell(
            row=8,
            column=column,
            value=header,
        )

        cell.font = Font(
            name="Arial",
            bold=True,
            color="FFFFFF",
        )

        cell.fill = header_fill

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )

        cell.border = thin_border

    worksheet.row_dimensions[8].height = 30

    # ======================================================
    # 9. GHI DANH SÁCH HỌC VIÊN
    # ======================================================

    for index, enrollment in enumerate(
        enrollments,
        start=1
    ):

        student = enrollment.student

        row = index + 8

        values = [
            index,
            student.id,
            student.get_full_name() or "Chưa cập nhật",
            student.email,
            class_group.course.title,
            class_group.name,
            (
                enrollment.enrolled_at.replace(tzinfo=None)
                if enrollment.enrolled_at
                else None
            ),
            "Đã thanh toán",
        ]

        for column, value in enumerate(
            values,
            start=1
        ):

            cell = worksheet.cell(
                row=row,
                column=column,
                value=value,
            )

            cell.font = Font(
                name="Arial",
                size=11,
            )

            cell.alignment = Alignment(
                vertical="center",
                wrap_text=True,
            )

            cell.border = thin_border

            if index % 2 == 0:
                cell.fill = alternate_fill

        # Căn giữa STT và mã học viên
        worksheet.cell(
            row=row,
            column=1
        ).alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

        worksheet.cell(
            row=row,
            column=2
        ).alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

        # Định dạng ngày đăng ký
        worksheet.cell(
            row=row,
            column=7
        ).number_format = "dd/mm/yyyy hh:mm"

        # Định dạng trạng thái thanh toán
        worksheet.cell(
            row=row,
            column=8
        ).font = Font(
            name="Arial",
            color="15803D",
            bold=True,
        )

        worksheet.row_dimensions[row].height = 25

    # ======================================================
    # 10. TRƯỜNG HỢP CHƯA CÓ HỌC VIÊN
    # ======================================================

    if total_students == 0:

        worksheet.merge_cells("A9:H9")

        empty_cell = worksheet["A9"]

        empty_cell.value = (
            "Chưa có học viên đã thanh toán trong lớp."
        )

        empty_cell.font = Font(
            italic=True,
            color="6B7280",
        )

        empty_cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

        worksheet.row_dimensions[9].height = 30

    # ======================================================
    # 11. ĐIỀU CHỈNH ĐỘ RỘNG CỘT
    # ======================================================

    widths = [
        8,   # STT
        14,  # Mã học viên
        28,  # Họ tên
        32,  # Gmail
        30,  # Khóa học
        22,  # Lớp học
        22,  # Ngày đăng ký
        20,  # Thanh toán
    ]

    for index, width in enumerate(
        widths,
        start=1
    ):

        worksheet.column_dimensions[
            get_column_letter(index)
        ].width = width

    # ======================================================
    # 12. CỐ ĐỊNH TIÊU ĐỀ VÀ BỘ LỌC
    # ======================================================

    worksheet.freeze_panes = "A9"

    if total_students > 0:

        worksheet.auto_filter.ref = (
            f"A8:H{worksheet.max_row}"
        )

    else:

        worksheet.auto_filter.ref = "A8:H8"

    # ======================================================
    # 13. LƯU FILE EXCEL VÀO BỘ NHỚ
    # ======================================================

    output = BytesIO()

    workbook.save(output)

    output.seek(0)

    # ======================================================
    # 14. TẠO RESPONSE TẢI FILE
    # ======================================================

    response = HttpResponse(
        output.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )

    # ======================================================
    # 15. TẠO TÊN FILE EXCEL
    # ======================================================

    course_name = safe_filename(
        class_group.course.title
    )

    class_name = safe_filename(
        class_group.name
    )

    filename = (
        f"HL_Course_{course_name}_{class_name}.xlsx"
    )

    response["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )

    # ======================================================
    # 16. TRẢ FILE EXCEL CHO GIẢNG VIÊN
    # ======================================================

    return response