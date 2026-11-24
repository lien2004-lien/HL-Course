
from django.db import transaction

from apps.enrollments.models import Enrollment
from apps.payments.models import Payment

from .models import Course, CourseClass


@transaction.atomic
def assign_enrollment_to_class(enrollment):
    """
    Phân lớp sau khi thanh toán được xác nhận.

    Quy tắc:
    - Chỉ phân lớp khi Payment đã PAID.
    - Một học viên không bị phân lớp hai lần.
    - Mỗi lớp không vượt quá max_students.
    - Tự tạo lớp mới khi các lớp hiện tại đã đầy.
    - Khóa Course để tuần tự hóa việc phân lớp
      của cùng một khóa học trên MySQL.
    """

    # Khóa khóa học trước để tránh nhiều tiến trình
    # đồng thời tạo lớp hoặc phân lớp vượt sĩ số.
    Course.objects.select_for_update().get(
        pk=enrollment.course_id
    )

    # Đọc lại Enrollment từ database.
    enrollment = (
        Enrollment.objects.select_for_update()
        .select_related("course", "student", "class_group")
        .get(pk=enrollment.pk)
    )

    # Kiểm tra Payment đã được xác nhận.
    payment = (
        Payment.objects.filter(enrollment=enrollment)
        .first()
    )

    if payment is None:
        return None

    if payment.status != Payment.Status.PAID:
        return None

    # Đảm bảo Payment thuộc đúng đăng ký.
    if (
        payment.student_id != enrollment.student_id
        or payment.course_id != enrollment.course_id
    ):
        raise ValueError(
            "Thông tin thanh toán không khớp với đăng ký học."
        )

    # Đã được phân lớp thì không phân lại.
    if enrollment.class_group_id:
        if (
            enrollment.class_group.course_id
            != enrollment.course_id
        ):
            raise ValueError(
                "Lớp hiện tại không thuộc khóa học đã đăng ký."
            )

        return enrollment.class_group

    course = enrollment.course

    # Tìm các lớp đang hoạt động của khóa học.
    classes = (
        CourseClass.objects.filter(
            course=course,
            is_active=True,
        )
        .order_by("id")
    )

    for class_group in classes:
        if class_group.student_count < class_group.max_students:
            enrollment.class_group = class_group
            enrollment.save(update_fields=["class_group"])
            return class_group

    # Không còn lớp nào có chỗ: tạo lớp mới.
    # Khóa Course ở trên giúp tránh tạo trùng
    # khi nhiều giao dịch cùng phân lớp.
    existing_names = set(
        CourseClass.objects.filter(
            course=course
        ).values_list("name", flat=True)
    )

    class_number = 1

    while f"Lớp {class_number:02d}" in existing_names:
        class_number += 1

    class_group = CourseClass.objects.create(
        name=f"Lớp {class_number:02d}",
        course=course,
        teacher=course.teacher,
        min_students=5,
        max_students=10,
        is_active=True,
    )

    enrollment.class_group = class_group
    enrollment.save(update_fields=["class_group"])

    return class_group
