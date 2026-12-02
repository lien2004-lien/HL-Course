from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.cong_giang_vien import base_context
from apps.courses.models import Schedule

from .models import DiemDanh


# ==========================================================
# 1. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
# ==========================================================

def kiem_tra_mo_lop(lop_hoc):

    # Kiểm tra lớp đã bị đóng.

    if not lop_hoc.is_active:

        return (
            "Lớp học đã đóng. "
            "Không thể xem hoặc xuất kết quả điểm danh."
        )

    # Kiểm tra sĩ số tối thiểu.

    if not lop_hoc.is_open:

        return (
            f"Lớp hiện có "
            f"{lop_hoc.student_count}/"
            f"{lop_hoc.min_students} "
            f"học viên đã thanh toán. "
            f"Cần thêm {lop_hoc.students_needed} "
            f"học viên để đủ điều kiện mở lớp. "
            f"Chưa thể xem hoặc xuất kết quả điểm danh."
        )

    return None


# ==========================================================
# 2. XEM KẾT QUẢ ĐIỂM DANH
# ==========================================================

@login_required
def ket_qua_diem_danh(request, buoi_hoc_id):

    # ======================================================
    # 2.1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if request.user.role != User.Role.TEACHER:

        return HttpResponseForbidden(
            "Bạn không có quyền truy cập."
        )

    # ======================================================
    # 2.2. LẤY THÔNG TIN BUỔI HỌC
    # ======================================================

    buoi_hoc = get_object_or_404(
        Schedule.objects.select_related(
            "class_group__course",
            "class_group__teacher",
            "teacher",
        ),
        pk=buoi_hoc_id,
    )

    lop_hoc = buoi_hoc.class_group

    # ======================================================
    # 2.3. KIỂM TRA QUYỀN PHỤ TRÁCH BUỔI HỌC
    # ======================================================

    if (
        buoi_hoc.teacher_id != request.user.id
        and lop_hoc.teacher_id != request.user.id
    ):

        return HttpResponseForbidden(
            "Bạn không được phụ trách buổi học này."
        )

    # ======================================================
    # 2.4. KIỂM TRA ĐIỀU KIỆN MỞ LỚP
    # ======================================================

    # Kiểm tra trước khi lấy dữ liệu điểm danh.
    #
    # Chặn cả xem kết quả và xuất Excel
    # khi lớp chưa đủ sĩ số hoặc đã đóng.

    loi_mo_lop = kiem_tra_mo_lop(lop_hoc)

    if loi_mo_lop:

        return HttpResponseForbidden(
            loi_mo_lop
        )

    # ======================================================
    # 2.5. LẤY KẾT QUẢ ĐIỂM DANH
    # ======================================================

    ket_qua = list(
        DiemDanh.objects
        .filter(
            buoi_hoc=buoi_hoc,
            lop_hoc=lop_hoc,
        )
        .select_related(
            "hoc_vien",
            "nguoi_diem_danh",
        )
        .order_by("hoc_vien__username")
    )

    # ======================================================
    # 2.6. THỐNG KÊ KẾT QUẢ ĐIỂM DANH
    # ======================================================

    tong = len(ket_qua)

    # Số học viên có mặt.

    co_mat = sum(
        item.trang_thai == DiemDanh.TrangThai.CO_MAT
        for item in ket_qua
    )

    # Số học viên vắng mặt.

    vang_mat = sum(
        item.trang_thai == DiemDanh.TrangThai.VANG_MAT
        for item in ket_qua
    )

    # Số học viên đi muộn.

    di_muon = sum(
        item.trang_thai == DiemDanh.TrangThai.DI_MUON
        for item in ket_qua
    )

    # Số học viên vắng có phép.

    co_phep = sum(
        item.trang_thai == DiemDanh.TrangThai.CO_PHEP
        for item in ket_qua
    )

    # ======================================================
    # 2.7. TÍNH TỶ LỆ CHUYÊN CẦN
    # ======================================================

    ty_le = round(
        (co_mat + di_muon) / tong * 100,
        1,
    ) if tong else 0

    # ======================================================
    # 3. XUẤT KẾT QUẢ ĐIỂM DANH RA EXCEL
    # ======================================================

    if request.GET.get("export") == "excel":

        from openpyxl import Workbook
        from openpyxl.styles import (
            Font,
            PatternFill,
            Alignment,
        )

        # ==================================================
        # 3.1. KHỞI TẠO FILE EXCEL
        # ==================================================

        workbook = Workbook()

        sheet = workbook.active

        sheet.title = "Diem danh"

        # ==================================================
        # 3.2. TIÊU ĐỀ FILE EXCEL
        # ==================================================

        sheet.merge_cells("A1:F1")

        sheet["A1"] = "KẾT QUẢ ĐIỂM DANH"

        sheet["A1"].font = Font(
            bold=True,
            size=16,
            color="142849",
        )

        sheet["A1"].alignment = Alignment(
            horizontal="center"
        )

        # ==================================================
        # 3.3. THÔNG TIN KHÓA HỌC VÀ LỚP HỌC
        # ==================================================

        sheet.append([
            "Khóa học:",
            lop_hoc.course.title,
        ])

        sheet.append([
            "Lớp học:",
            lop_hoc.name,
        ])

        sheet.append([
            "Ngày học:",
            buoi_hoc.class_date.strftime("%d/%m/%Y")
            if buoi_hoc.class_date else "",
        ])

        sheet.append([])

        # ==================================================
        # 3.4. TIÊU ĐỀ CÁC CỘT
        # ==================================================

        sheet.append([
            "STT",
            "Họ và tên",
            "Email",
            "Trạng thái",
            "Ghi chú",
            "Cập nhật lúc",
        ])

        for cell in sheet[6]:

            cell.font = Font(
                bold=True,
                color="FFFFFF",
            )

            cell.fill = PatternFill(
                fill_type="solid",
                fgColor="2563EB",
            )

        # ==================================================
        # 3.5. GHI DỮ LIỆU ĐIỂM DANH
        # ==================================================

        for index, item in enumerate(
            ket_qua,
            start=1,
        ):

            sheet.append([

                index,

                item.hoc_vien.get_full_name()
                or item.hoc_vien.username,

                item.hoc_vien.email,

                item.get_trang_thai_display(),

                item.ghi_chu,

                timezone.localtime(
                    item.thoi_gian_diem_danh
                ).strftime("%H:%M %d/%m/%Y"),

            ])

        # ==================================================
        # 3.6. NGĂN CHÈN CÔNG THỨC EXCEL
        # ==================================================

        # Không cho dữ liệu văn bản của người dùng
        # trở thành công thức Excel.

        for row in sheet.iter_rows():

            for cell in row:

                if cell.data_type == "f":

                    cell.data_type = "s"

        # ==================================================
        # 3.7. ĐỊNH DẠNG CHIỀU RỘNG CỘT
        # ==================================================

        widths = {
            "A": 15,
            "B": 32,
            "C": 36,
            "D": 22,
            "E": 40,
            "F": 25,
        }

        for column, width in widths.items():

            sheet.column_dimensions[column].width = width

        # Cố định hàng tiêu đề.

        sheet.freeze_panes = "A7"

        # ==================================================
        # 3.8. LƯU FILE EXCEL VÀO BỘ NHỚ
        # ==================================================

        output = BytesIO()

        workbook.save(output)

        output.seek(0)

        # ==================================================
        # 3.9. TRẢ FILE EXCEL CHO GIẢNG VIÊN
        # ==================================================

        response = HttpResponse(
            output.getvalue(),
            content_type=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
        )

        response["Content-Disposition"] = (
            f'attachment; filename="diem_danh_{buoi_hoc.id}.xlsx"'
        )

        return response

    # ======================================================
    # 4. CONTEXT CHO GIAO DIỆN HL-COURSE
    # ======================================================

    context = base_context(
        request,
        "attendance",
        "Kết quả điểm danh",
    )

    context.update({

        "buoi_hoc": buoi_hoc,

        "lop_hoc": lop_hoc,

        "ket_qua": ket_qua,

        "tong": tong,

        "co_mat": co_mat,

        "vang_mat": vang_mat,

        "di_muon": di_muon,

        "co_phep": co_phep,

        "ty_le": ty_le,

    })

    # ======================================================
    # 5. HIỂN THỊ GIAO DIỆN
    # ======================================================

    return render(
        request,
        "diem_danh/ket_qua_diem_danh.html",
        context,
    )