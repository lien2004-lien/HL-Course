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
    - Không phân lớp trùng cho học viên.
    - Lớp chưa đủ sĩ số vẫn tiếp nhận học viên.
    - Lớp đủ sĩ số tối thiểu được phép mở lớp.
    - Không vượt quá sĩ số tối đa.
    - Tự tạo lớp mới khi các lớp đã đầy.
    - Không phân học viên vào lớp đã đóng.
    """

    # ==========================================
    # 1. KHÓA KHÓA HỌC
    # ==========================================

    # Tránh nhiều tiến trình đồng thời phân lớp
    # vượt sĩ số hoặc tạo lớp trùng.

    Course.objects.select_for_update().get(
        pk=enrollment.course_id
    )

    # ==========================================
    # 2. ĐỌC LẠI THÔNG TIN ĐĂNG KÝ
    # ==========================================

    enrollment = (
        Enrollment.objects.select_for_update()
        .select_related(
            "course",
            "student",
            "class_group",
        )
        .get(pk=enrollment.pk)
    )

    # ==========================================
    # 3. KIỂM TRA THANH TOÁN
    # ==========================================

    payment = (
        Payment.objects
        .filter(enrollment=enrollment)
        .first()
    )

    if payment is None:
        return None

    if payment.status != Payment.Status.PAID:
        return None

    # Kiểm tra thông tin thanh toán có khớp
    # với thông tin đăng ký khóa học hay không.

    if (
        payment.student_id != enrollment.student_id
        or payment.course_id != enrollment.course_id
    ):
        raise ValueError(
            "Thông tin thanh toán không khớp "
            "với đăng ký học."
        )

    # ==========================================
    # 4. KIỂM TRA HỌC VIÊN ĐÃ ĐƯỢC PHÂN LỚP
    # ==========================================

    if enrollment.class_group_id:

        if (
            enrollment.class_group.course_id
            != enrollment.course_id
        ):
            raise ValueError(
                "Lớp hiện tại không thuộc "
                "khóa học đã đăng ký."
            )

        return enrollment.class_group

    course = enrollment.course

    # ==========================================
    # 5. TÌM LỚP CÒN KHẢ NĂNG TIẾP NHẬN
    # ==========================================

    # is_active=True nghĩa là lớp chưa bị đóng.
    #
    # Bao gồm cả:
    # - Lớp đang chờ đủ sĩ số.
    # - Lớp đã mở nhưng vẫn còn chỗ trống.
    #
    # Không sử dụng is_open để lọc phân lớp,
    # vì lớp chưa đủ sĩ số vẫn cần nhận học viên.

    classes = (
        CourseClass.objects.filter(
            course=course,
            is_active=True,
        )
        .order_by("id")
    )

    for class_group in classes:

        # Kiểm tra lớp chưa đóng và chưa đầy.

        if class_group.can_accept_students:

            enrollment.class_group = class_group

            enrollment.save(
                update_fields=["class_group"]
            )

            # Khi sĩ số đạt min_students,
            # thuộc tính is_open tự động trả về True.
            #
            # Không cần thay đổi is_active
            # hoặc cập nhật trạng thái trong database.

            return class_group

    # ==========================================
    # 6. TẠO LỚP MỚI KHI KHÔNG CÒN CHỖ
    # ==========================================

    existing_names = set(
        CourseClass.objects.filter(
            course=course
        ).values_list(
            "name",
            flat=True,
        )
    )

    class_number = 1

    # Tìm tên lớp chưa được sử dụng.

    while f"Lớp {class_number:02d}" in existing_names:
        class_number += 1

    # Lớp mới được phép tiếp nhận học viên,
    # nhưng chưa được phép tổ chức giảng dạy
    # nếu chưa đủ sĩ số tối thiểu.

    class_group = CourseClass.objects.create(
        name=f"Lớp {class_number:02d}",
        course=course,
        teacher=course.teacher,
        min_students=5,
        max_students=10,
        is_active=True,
    )

    # ==========================================
    # 7. PHÂN HỌC VIÊN VÀO LỚP MỚI
    # ==========================================

    enrollment.class_group = class_group

    enrollment.save(
        update_fields=["class_group"]
    )

    return class_group