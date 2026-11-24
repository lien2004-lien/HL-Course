
from django.urls import path


from .danh_sach_buoi_hoc import danh_sach_buoi_hoc
from .diem_danh_buoi_hoc import diem_danh_buoi_hoc

from .lich_su_diem_danh import lich_su_diem_danh


app_name = "diem_danh"

urlpatterns = [
    
    path(
        "lop-hoc/<int:lop_hoc_id>/buoi-hoc/",
        danh_sach_buoi_hoc,
        name="danh_sach_buoi_hoc",
    ),
    path(
        "buoi-hoc/<int:buoi_hoc_id>/",
        diem_danh_buoi_hoc,
        name="diem_danh_buoi_hoc",
    ),

    path(
        "lich-su/",
        lich_su_diem_danh,
        name="lich_su_diem_danh",
    ),
]
