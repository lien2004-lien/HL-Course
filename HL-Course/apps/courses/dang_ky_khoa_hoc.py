
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect

from .models import Course
from apps.enrollments.models import Enrollment
from apps.payments.models import Payment
from apps.notifications.admin_alerts import notify_admins


@login_required
def enroll_course(request, course_id):

    # Chỉ học viên mới được đăng ký
    if request.user.role != "student":
        messages.error(
            request,
            "Chỉ học viên mới được đăng ký khóa học."
        )
        return redirect("courses:course_list")

    # Chỉ cho phép đăng ký bằng POST
    if request.method != "POST":
        return redirect("accounts:student_dashboard")

    # Chỉ đăng ký khóa học đang hoạt động
    course = get_object_or_404(
        Course,
        id=course_id,
        is_active=True,
    )

    with transaction.atomic():

        # Tìm hoặc tạo đăng ký học
        enrollment, created = Enrollment.objects.get_or_create(
            student=request.user,
            course=course,
        )

        # Khóa Enrollment để tránh hai yêu cầu
        # cùng tạo hoặc cập nhật Payment.
        enrollment = (
            Enrollment.objects.select_for_update()
            .get(pk=enrollment.pk)
        )

        # Mỗi Enrollment chỉ có tối đa một Payment
        # vì Payment.enrollment là OneToOneField.
        payment = Payment.objects.filter(
            enrollment=enrollment
        ).first()

        # Trường hợp đã thanh toán
        if payment and payment.status == Payment.Status.PAID:
            messages.warning(
                request,
                "Bạn đã thanh toán khóa học này rồi."
            )
            return redirect("accounts:student_dashboard")

        # Trường hợp đang chờ thanh toán
        if payment and payment.status in (Payment.Status.PENDING, Payment.Status.REJECTED):
            return redirect(
                "payments:payment_detail",
                payment_id=payment.id,
            )

        # Trường hợp giao dịch trước đã bị hủy:
        # Sử dụng lại Payment để không vi phạm
        # ràng buộc OneToOneField.
        if payment and payment.status == Payment.Status.CANCELLED:

            payment.status = Payment.Status.PENDING
            payment.amount = course.price
            payment.payment_proof = None
            payment.paid_at = None

            payment.save(
                update_fields=[
                    "status",
                    "amount",
                    "payment_proof",
                    "paid_at",
                ]
            )

        # Trường hợp đăng ký mới chưa có Payment
        if payment is None:
            payment = Payment.objects.create(
                student=request.user,
                course=course,
                enrollment=enrollment,
                amount=course.price,
                status=Payment.Status.PENDING,
            )

    # Thông báo đúng một lần khi tạo đăng ký mới; chỉ sau khi commit.
    if created:
        student_id = request.user.pk
        student_name = request.user.username
        course_title = course.title
        enrollment_id = enrollment.pk
        transaction.on_commit(
            lambda: notify_admins(
                title="Đăng ký khóa học mới",
                message=(
                    f"Học viên {student_name} đăng ký khóa {course_title} "
                    f"(mã đăng ký #{enrollment_id}). "
                    "Vui lòng kiểm tra mục Thanh toán."
                ),
                sender_id=student_id,
            )
        )

    # Chuyển đến trang thanh toán
    return redirect(
        "payments:payment_detail",
        payment_id=payment.id,
    )
