from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect

from .models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment
from apps.notifications.admin_alerts import notify_admins


# ==========================================
# CHỨC NĂNG ĐĂNG KÝ KHÓA HỌC
# ==========================================

@login_required
def enroll_course(request, course_id):

    # ==========================================
    # 1. KIỂM TRA QUYỀN HỌC VIÊN
    # ==========================================

    if request.user.role != "student":
        messages.error(
            request,
            "Chỉ học viên mới được đăng ký khóa học."
        )

        return redirect("courses:course_list")

    # ==========================================
    # 2. CHỈ CHO PHÉP ĐĂNG KÝ BẰNG POST
    # ==========================================

    if request.method != "POST":
        return redirect("accounts:student_dashboard")

    # ==========================================
    # 3. KIỂM TRA KHÓA HỌC
    # ==========================================

    course = get_object_or_404(
        Course,
        id=course_id,
        is_active=True,
    )

    # ==========================================
    # 4. XỬ LÝ ĐĂNG KÝ TRONG TRANSACTION
    # ==========================================

    with transaction.atomic():

        # Tìm đăng ký đã tồn tại hoặc tạo mới.
        enrollment, created = Enrollment.objects.get_or_create(
            student=request.user,
            course=course,
        )

        # Khóa bản ghi đăng ký.
        enrollment = (
            Enrollment.objects.select_for_update()
            .get(pk=enrollment.pk)
        )

        # Mỗi Enrollment chỉ có một Payment.
        payment = Payment.objects.filter(
            enrollment=enrollment
        ).first()

        # ======================================
        # 5. ĐÃ THANH TOÁN
        # ======================================

        if payment and payment.status == Payment.Status.PAID:

            messages.info(
                request,
                "Bạn đã thanh toán khóa học này. "
                "Vui lòng xem khóa học của tôi."
            )

            return redirect(
                "accounts:student_dashboard"
            )

        # ======================================
        # 6. ĐANG CHỜ DUYỆT
        # ======================================

        if payment and payment.status == Payment.Status.PENDING:

            if payment.payment_proof:

                messages.info(
                    request,
                    "Bạn đã gửi biên lai. "
                    "Giao dịch đang chờ Admin duyệt."
                )

            else:

                messages.info(
                    request,
                    "Bạn đã đăng ký khóa học này. "
                    "Vui lòng hoàn tất thanh toán."
                )

            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

        # ======================================
        # 7. THANH TOÁN BỊ TỪ CHỐI
        # ======================================

        if payment and payment.status == Payment.Status.REJECTED:

            messages.warning(
                request,
                "Thanh toán của bạn đã bị từ chối. "
                "Vui lòng xem lý do và gửi lại biên lai."
            )

            # Không tạo Payment mới.
            # Không tự đổi trạng thái thành PENDING.
            # Học viên phải gửi lại biên lai trước.
            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

        # ======================================
        # 8. GIAO DỊCH ĐÃ HỦY
        # ======================================

        if payment and payment.status == Payment.Status.CANCELLED:

            # Sử dụng lại Payment hiện tại.
            payment.status = Payment.Status.PENDING
            payment.amount = course.price
            payment.payment_proof = None
            payment.paid_at = None

            # Xóa dữ liệu từ chối cũ nếu có.
            payment.rejection_reason = ""
            payment.rejected_at = None

            payment.save(
                update_fields=[
                    "status",
                    "amount",
                    "payment_proof",
                    "paid_at",
                    "rejection_reason",
                    "rejected_at",
                ]
            )

            messages.info(
                request,
                "Giao dịch đã hủy trước đó được mở lại. "
                "Vui lòng thực hiện thanh toán."
            )

        # ======================================
        # 9. TẠO PAYMENT NẾU CHƯA CÓ
        # ======================================

        if payment is None:

            payment = Payment.objects.create(
                student=request.user,
                course=course,
                enrollment=enrollment,
                amount=course.price,
                status=Payment.Status.PENDING,
            )

        # ======================================
        # 10. THÔNG BÁO ĐĂNG KÝ MỚI
        # ======================================

        if created:

            student_id = request.user.pk
            student_name = request.user.username
            course_title = course.title
            enrollment_id = enrollment.pk

            transaction.on_commit(
                lambda: notify_admins(
                    title="Đăng ký khóa học mới",
                    message=(
                        f"Học viên {student_name} "
                        f"đăng ký khóa {course_title} "
                        f"(mã đăng ký #{enrollment_id}). "
                        "Vui lòng kiểm tra mục Thanh toán."
                    ),
                    sender_id=student_id,
                )
            )

    # ==========================================
    # 11. CHUYỂN ĐẾN TRANG THANH TOÁN
    # ==========================================

    return redirect(
        "payments:payment_detail",
        payment_id=payment.id,
    )