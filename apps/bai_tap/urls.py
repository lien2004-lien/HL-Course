from django.urls import path

from .giao_bai_tap import giao_bai_tap

from .nop_bai import nop_bai
from .quan_ly_bai_nop import danh_sach_bai_nop, cham_bai

from .phan_hoi_bai_tap import gui_phan_hoi_bai_tap

app_name = "bai_tap"


urlpatterns = [
    path(
        "lop-hoc/<int:lop_hoc_id>/giao-bai/",
        giao_bai_tap,
        name="giao_bai_tap",
    ),

    path(
        "bai-tap/<int:bai_tap_id>/nop/",
        nop_bai,
        name="nop_bai",
    ), 

    path(
    "bai-tap/<int:bai_tap_id>/bai-nop/",
    danh_sach_bai_nop,
    name="danh_sach_bai_nop",
),
path(
    "bai-nop/<int:bai_nop_id>/cham/",
    cham_bai,
    name="cham_bai",
),  

path(
    "bai-nop/<int:bai_nop_id>/phan-hoi/",
    gui_phan_hoi_bai_tap,
    name="gui_phan_hoi_bai_tap",
),
]