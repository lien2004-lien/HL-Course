from django.urls import path

from . import thanh_toan
from . import lich_su_thanh_toan
from . import hoa_don


app_name = "payments"


urlpatterns = [

    # ==========================================
    # 1. TRANG THANH TOÁN
    # ==========================================

    path(
        "<int:payment_id>/",
        thanh_toan.thanh_toan,
        name="payment_detail",
    ),

    # ==========================================
    # 2. LỊCH SỬ THANH TOÁN
    # ==========================================

    path(
        "history/",
        lich_su_thanh_toan.payment_history,
        name="payment_history",
    ),

    # ==========================================
    # 3. PHIẾU XÁC NHẬN THANH TOÁN
    # ==========================================

    path(
        "<int:payment_id>/invoice/",
        hoa_don.payment_invoice,
        name="payment_invoice",
    ),

]