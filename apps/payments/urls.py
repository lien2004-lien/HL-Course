
from django.urls import path

from . import thanh_toan
from . import lich_su_thanh_toan
from . import hoa_don
from . import sepay_webhook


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

    # ==========================================
    # 4. WEBHOOK THANH TOÁN TỰ ĐỘNG SEPAY
    # ==========================================

    path(
        "sepay/webhook/",
        sepay_webhook.sepay_webhook,
        name="sepay_webhook",
    ),

    # ==========================================
    # 5. API KIỂM TRA TRẠNG THÁI THANH TOÁN
    # ==========================================

    path(
        "<int:payment_id>/status/",
        thanh_toan.kiem_tra_trang_thai_thanh_toan,
        name="payment_status",
    ),

]
