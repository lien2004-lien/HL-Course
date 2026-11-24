from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Max, Min
from django.shortcuts import render

from apps.courses.models import CourseClass
from apps.notifications.models import Notification


# ==========================================================
# LỊCH SỬ THÔNG BÁO CỦA GIẢNG VIÊN
# ==========================================================

@login_required
def teacher_notification_history(request):

    # ======================================================
    # 1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================================

    if getattr(request.user, "role", "") != "teacher":
        raise PermissionDenied(
            "Chỉ giảng viên được xem lịch sử thông báo."
        )

    teacher = request.user

    # ======================================================
    # 2. LẤY DANH SÁCH LỚP GIẢNG VIÊN PHỤ TRÁCH
    # ======================================================

    classes = (
        CourseClass.objects
        .filter(
            teacher=teacher
        )
        .select_related(
            "course"
        )
        .order_by(
            "course__title",
            "name",
        )
    )

    # ======================================================
    # 3. LẤY THAM SỐ LỌC THEO LỚP
    # ======================================================

    class_id = request.GET.get(
        "class_id", ""
    ).strip()

    # ======================================================
    # 4. LẤY THÔNG BÁO DO GIẢNG VIÊN GỬI
    # ======================================================

    notifications = (
        Notification.objects
        .filter(
            sender=teacher,
            class_group__teacher=teacher,
        )
    )

    # ======================================================
    # 5. LỌC THÔNG BÁO THEO LỚP
    # ======================================================

    if class_id:

        if class_id.isdigit():

            notifications = notifications.filter(
                class_group_id=int(class_id)
            )

        else:

            notifications = notifications.none()

    # ======================================================
    # 6. KHỞI TẠO DANH SÁCH LỊCH SỬ
    # ======================================================

    history = []

    # ======================================================
    # 7. XỬ LÝ THÔNG BÁO CÓ BATCH_ID
    # ======================================================

    # Một lần gửi có thể tạo nhiều bản ghi Notification.
    #
    # Ví dụ:
    # - Giảng viên gửi thông báo cho 15 học viên.
    # - Database lưu 15 Notification.
    # - Tất cả có chung batch_id.
    # - Trang lịch sử chỉ hiển thị một lần gửi.

    grouped_notifications = (
        notifications
        .filter(
            batch_id__isnull=False
        )
        .order_by()
        .values(
            "batch_id",
            "class_group_id",
            "class_group__name",
            "class_group__course__title",
            "title",
            "message",
        )
        .annotate(
            recipient_count=Count(
                "recipient_id",
                distinct=True,
            ),
            sent_at=Min(
                "created_at"
            ),
            last_notification_id=Max(
                "id"
            ),
        )
    )

    # ======================================================
    # 8. ĐƯA CÁC ĐỢT GỬI MỚI VÀO LỊCH SỬ
    # ======================================================

    for item in grouped_notifications:

        history.append(
            {
                "batch_id": item["batch_id"],

                "class_name": (
                    item["class_group__name"]
                ),

                "course_title": (
                    item["class_group__course__title"]
                ),

                "title": item["title"],

                "message": item["message"],

                "recipient_count": (
                    item["recipient_count"]
                ),

                "sent_at": (
                    item["sent_at"]
                ),

                "sort_id": (
                    item["last_notification_id"]
                ),

                "is_legacy": False,
            }
        )

    # ======================================================
    # 9. XỬ LÝ THÔNG BÁO CŨ KHÔNG CÓ BATCH_ID
    # ======================================================

    # Các thông báo cũ được nhóm gần đúng theo:
    #
    # - Lớp học
    # - Tiêu đề
    # - Nội dung
    # - Thời gian gửi (đến giây)
    #
    # Lưu ý:
    # Hai lần gửi có cùng nội dung trong cùng một giây
    # có thể bị gộp thành một mục lịch sử.

    legacy_notifications = (
        notifications
        .filter(
            batch_id__isnull=True
        )
        .select_related(
            "class_group__course"
        )
        .order_by(
            "created_at",
            "id",
        )
    )

    legacy_groups = {}

    # ======================================================
    # 10. NHÓM THÔNG BÁO CŨ
    # ======================================================

    for notification in legacy_notifications:

        sent_second = (
            notification.created_at.replace(
                microsecond=0
            )
        )

        group_key = (
            notification.class_group_id,
            notification.title,
            notification.message,
            sent_second,
        )

        # --------------------------------------------------
        # TẠO NHÓM MỚI
        # --------------------------------------------------

        if group_key not in legacy_groups:

            legacy_groups[group_key] = {
                "batch_id": None,

                "class_name": (
                    notification.class_group.name
                ),

                "course_title": (
                    notification.class_group.course.title
                ),

                "title": notification.title,

                "message": notification.message,

                "recipient_ids": set(),

                "sent_at": notification.created_at,

                "sort_id": notification.pk,

                "is_legacy": True,
            }

        # --------------------------------------------------
        # CẬP NHẬT THÔNG TIN NHÓM
        # --------------------------------------------------

        group = legacy_groups[group_key]

        group["recipient_ids"].add(
            notification.recipient_id
        )

        # Lấy thời gian sớm nhất của đợt gửi
        if notification.created_at < group["sent_at"]:
            group["sent_at"] = notification.created_at

        # Lấy ID lớn nhất để hỗ trợ sắp xếp
        group["sort_id"] = max(
            group["sort_id"],
            notification.pk,
        )

    # ======================================================
    # 11. ĐƯA THÔNG BÁO CŨ VÀO LỊCH SỬ
    # ======================================================

    for group in legacy_groups.values():

        history.append(
            {
                "batch_id": None,

                "class_name": (
                    group["class_name"]
                ),

                "course_title": (
                    group["course_title"]
                ),

                "title": (
                    group["title"]
                ),

                "message": (
                    group["message"]
                ),

                "recipient_count": len(
                    group["recipient_ids"]
                ),

                "sent_at": (
                    group["sent_at"]
                ),

                "sort_id": (
                    group["sort_id"]
                ),

                "is_legacy": True,
            }
        )

    # ======================================================
    # 12. SẮP XẾP LỊCH SỬ MỚI NHẤT TRƯỚC
    # ======================================================

    history.sort(
        key=lambda item: (
            item["sent_at"],
            item["sort_id"],
        ),
        reverse=True,
    )

    # ======================================================
    # 13. PHÂN TRANG LỊCH SỬ
    # ======================================================

    paginator = Paginator(
        history,
        10,
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    # ======================================================
    # 14. TRẢ DỮ LIỆU VỀ TEMPLATE
    # ======================================================

    context = {
        "classes": classes,

        "selected_class_id": class_id,

        "page_obj": page_obj,

        "total_batches": len(history),
    }

    return render(
        request,
        "accounts/lich_su_thong_bao.html",
        context,
    )