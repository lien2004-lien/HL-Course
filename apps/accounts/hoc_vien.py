from django.contrib.auth.decorators import login_required
from django.db.models import Q, Prefetch, Count, F
from django.shortcuts import redirect, render

from apps.courses.models import Course, CourseClass
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment
from apps.bai_tap.models import BaiTap, BaiNop
from apps.diem_danh.models import DiemDanh


# ==========================================================
# 1. LẤY DANH SÁCH LỚP ĐỦ ĐIỀU KIỆN MỞ
# ==========================================================

def lay_danh_sach_lop_da_mo():

    return (
        CourseClass.objects
        .filter(
            is_active=True,
        )
        .annotate(
            paid_student_count=Count(
                "enrollments",
                filter=Q(
                    enrollments__payment__status=Payment.Status.PAID
                ),
                distinct=True,
            )
        )
        .filter(
            paid_student_count__gte=F("min_students")
        )
        .order_by()
        .values_list("id", flat=True)
    )


# ==========================================================
# 2. TRANG HỌC VIÊN
# ==========================================================

@login_required
def student_dashboard(request):

    # ======================================================
    # 2.1. KIỂM TRA QUYỀN HỌC VIÊN
    # ======================================================

    if request.user.role != "student":
        return redirect("home")

    # ======================================================
    # 2.2. DANH SÁCH KHÓA HỌC ĐANG MỞ ĐĂNG KÝ
    # ======================================================

    courses = Course.objects.filter(
        is_active=True
    )

    # ======================================================
    # 2.3. DANH SÁCH LỚP ĐÃ ĐỦ SĨ SỐ
    # ======================================================

    danh_sach_lop_da_mo = (
        lay_danh_sach_lop_da_mo()
    )

    # ======================================================
    # 2.4. LẤY BÀI TẬP CỦA HỌC VIÊN
    # ======================================================

    # Chỉ lấy bài tập đang hoạt động
    # thuộc các lớp đã đủ điều kiện mở.

    bai_tap_queryset = (
        BaiTap.objects
        .filter(
            dang_hoat_dong=True,
            lop_hoc_id__in=danh_sach_lop_da_mo,
        )
        .prefetch_related(
            Prefetch(
                "cac_lan_nop",
                queryset=(
                    BaiNop.objects
                    .filter(
                        hoc_vien=request.user
                    )
                    .prefetch_related(
                        "cac_phan_hoi__nguoi_gui"
                    )
                ),
                to_attr="bai_nop_cua_hoc_vien",
            )
        )
        .order_by("-ngay_tao")
    )

    # ======================================================
    # 2.5. LẤY KHÓA HỌC ĐÃ ĐĂNG KÝ
    # ======================================================

    # Không lọc bỏ lớp chưa đủ sĩ số.
    # Học viên vẫn được xem thông tin khóa học
    # và lớp đã được phân.

    my_enrollments = (
        Enrollment.objects
        .filter(
            student=request.user,
        )
        .filter(
            Q(course__price__lte=0)
            | Q(payment__status=Payment.Status.PAID)
        )
        .select_related(
            "course",
            "class_group",
            "class_group__teacher",
        )
        .prefetch_related(
            Prefetch(
                "class_group__danh_sach_bai_tap",
                queryset=bai_tap_queryset,
                to_attr="bai_tap_hien_thi",
            )
        )
        .order_by("-enrolled_at")
    )

    # ======================================================
    # 2.6. KIỂM TRA HỌC VIÊN CÓ LỚP ĐÃ MỞ HAY KHÔNG
    # ======================================================

    # Nếu học viên có ít nhất một lớp đã mở:
    # - Hiển thị nút thời khóa biểu.
    # - Hiển thị nút lịch sử điểm danh.
    #
    # Nếu tất cả các lớp đều chưa mở:
    # - Ẩn các nút chức năng học tập.
    # - Vẫn hiển thị thông tin khóa học và lớp.

    has_open_class = my_enrollments.filter(
        class_group_id__in=danh_sach_lop_da_mo
    ).exists()

    # ======================================================
    # 2.7. LẤY LỊCH SỬ ĐIỂM DANH
    # ======================================================

    # Chỉ lấy dữ liệu điểm danh của học viên
    # đang đăng nhập và thuộc lớp đã mở.

    danh_sach_diem_danh = (
        DiemDanh.objects
        .filter(
            hoc_vien=request.user,
            lop_hoc_id__in=danh_sach_lop_da_mo,
        )
        .select_related(
            "buoi_hoc",
            "lop_hoc",
            "lop_hoc__course",
        )
        .order_by(
            "-buoi_hoc__class_date",
            "-buoi_hoc__start_time",
            "-id",
        )
    )

    # ======================================================
    # 2.8. THỐNG KÊ ĐIỂM DANH
    # ======================================================

    thong_ke = danh_sach_diem_danh.aggregate(

        tong_so_buoi=Count("id"),

        so_buoi_co_mat=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.CO_MAT
            ),
        ),

        so_buoi_vang=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.VANG_MAT
            ),
        ),

        so_buoi_di_muon=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.DI_MUON
            ),
        ),

        so_buoi_co_phep=Count(
            "id",
            filter=Q(
                trang_thai=DiemDanh.TrangThai.CO_PHEP
            ),
        ),

    )

    # ======================================================
    # 2.9. LẤY KẾT QUẢ THỐNG KÊ
    # ======================================================

    tong_so_buoi = thong_ke["tong_so_buoi"]

    so_buoi_co_mat = thong_ke["so_buoi_co_mat"]

    so_buoi_vang = thong_ke["so_buoi_vang"]

    so_buoi_di_muon = thong_ke["so_buoi_di_muon"]

    so_buoi_co_phep = thong_ke["so_buoi_co_phep"]

    # ======================================================
    # 2.10. TÍNH TỶ LỆ THAM DỰ
    # ======================================================

    # Có mặt và đi muộn đều được tính
    # là đã tham dự buổi học.

    so_buoi_tham_du = (
        so_buoi_co_mat + so_buoi_di_muon
    )

    ty_le_tham_du = (
        round(
            so_buoi_tham_du / tong_so_buoi * 100,
            2,
        )
        if tong_so_buoi > 0
        else 0
    )

    # ======================================================
    # 2.11. CONTEXT CHO GIAO DIỆN HỌC VIÊN
    # ======================================================

    context = {

        # Danh sách khóa học.

        "courses": courses,

        # Danh sách khóa học đã đăng ký.

        "my_enrollments": my_enrollments,

        # Kiểm tra học viên có lớp đã mở.

        "has_open_class": has_open_class,

        # Dữ liệu điểm danh.

        "danh_sach_diem_danh": danh_sach_diem_danh,

        "tong_so_buoi": tong_so_buoi,

        "so_buoi_co_mat": so_buoi_co_mat,

        "so_buoi_vang": so_buoi_vang,

        "so_buoi_di_muon": so_buoi_di_muon,

        "so_buoi_co_phep": so_buoi_co_phep,

        "ty_le_tham_du": ty_le_tham_du,

    }

    # ======================================================
    # 2.12. HIỂN THỊ TRANG HỌC VIÊN
    # ======================================================

    return render(
        request,
        "accounts/student_dashboard.html",
        context,
    )