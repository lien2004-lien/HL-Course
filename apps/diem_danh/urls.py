from django.urls import path

from .danh_sach_buoi_hoc import danh_sach_buoi_hoc
from .diem_danh_buoi_hoc import diem_danh_buoi_hoc
from .lich_su_diem_danh import lich_su_diem_danh
from .ket_qua_diem_danh import ket_qua_diem_danh


app_name = "diem_danh"


urlpatterns = [

    # DANH SÁCH BUỔI HỌC CỦA LỚP

    path(
        "lop-hoc/<int:lop_hoc_id>/buoi-hoc/",
        danh_sach_buoi_hoc,
        name="danh_sach_buoi_hoc",
    ),

    # THỰC HIỆN VÀ CHỈNH SỬA ĐIỂM DANH

    path(
        "buoi-hoc/<int:buoi_hoc_id>/",
        diem_danh_buoi_hoc,
        name="diem_danh_buoi_hoc",
    ),

    # XEM KẾT QUẢ ĐIỂM DANH VÀ XUẤT EXCEL

    path(
        "buoi-hoc/<int:buoi_hoc_id>/ket-qua/",
        ket_qua_diem_danh,
        name="ket_qua_diem_danh",
    ),

    # LỊCH SỬ ĐIỂM DANH CỦA HỌC VIÊN

    path(
        "lich-su/",
        lich_su_diem_danh,
        name="lich_su_diem_danh",
    ),

]