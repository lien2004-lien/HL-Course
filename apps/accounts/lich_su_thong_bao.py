
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Max, Min
from django.shortcuts import render

from apps.courses.models import CourseClass
from apps.notifications.models import Notification


# ==========================================
# LỊCH SỬ THÔNG BÁO CỦA GIẢNG VIÊN
# ==========================================
@login_required
def teacher_notification_history(request):

    # ======================================
    # 1. KIỂM TRA QUYỀN GIẢNG VIÊN
    # ======================================
    if getattr(request.user, "role", "") != "teacher":
        raise PermissionDenied(
            "Chỉ giảng viên được xem lịch sử thông báo."
        )

    # ======================================
    # 2. DANH SÁCH LỚP CỦA GIẢNG VIÊN
    # ======================================
    classes = (
        CourseClass.objects
        .filter(teacher=request.user)
        .select_related("course")
        .order_by("course__title", "name")
    )

    # ======================================
    # 3. LẤY THAM SỐ LỌC THEO LỚP
    # ======================================
    class_id = request.GET.get(
        "class_id", ""
    ).strip()

    # ======================================
    # 4. LẤY THÔNG BÁO DO GIẢNG VIÊN GỬI
    # ======================================
    notifications = Notification.objects.filter(
        sender=request.user,
        class_group__teacher=request.user,
    )

    # Lọc theo lớp nếu có lựa chọn
    if class_id:

        if class_id.isdigit():

            notifications = notifications.filter(
                class_group_id=int(class_id)
            )

        else:
            notifications = notifications.none()

    # ======================================
    # 5. DANH SÁCH LỊCH SỬ
    # ======================================
    history = []

    # ======================================
    # 6. XỬ LÝ THÔNG BÁO MỚI CÓ BATCH_ID
    # ======================================
    # Các thông báo thuộc cùng một lần gửi
    # sẽ có cùng batch_id.
    #
    # Ví dụ:
    # 8 học viên nhận -> 8 bản ghi Notification
    # nhưng chỉ hiển thị 1 mục lịch sử.
    # ======================================

    grouped_notifications = (
        notifications
        .filter(batch_id__isnull=False)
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
            sent_at=Min("created_at"),
            last_notification_id=Max("id"),
        )
    )

    for item in grouped_notifications:

        history.append({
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
            "sent_at": item["sent_at"],
            "sort_id": (
                item["last_notification_id"]
            ),
            "is_legacy": False,
        })

    # ======================================
    # 7. XỬ LÝ THÔNG BÁO CŨ CHƯA CÓ BATCH_ID
    # ======================================
    # Những thông báo cũ chưa được lưu
    # batch_id nên cần nhóm gần đúng.
    #
    # Điều kiện nhóm:
    # - Cùng lớp học
    # - Cùng tiêu đề
    # - Cùng nội dung
    # - Cùng thời gian gửi đến giây
    #
    # Lưu ý:
    # Hai lần gửi giống nhau trong cùng
    # một giây có thể bị gộp nhầm.
    # ======================================

    legacy_notifications = (
        notifications
        .filter(batch_id__isnull=True)
        .select_related(
            "class_group__course"
        )
        .order_by(
            "created_at",
            "id",
        )
    )

    legacy_groups = {}

    for notification in legacy_notifications:

        # Bỏ phần microsecond để các thông báo
        # gửi cùng lúc có thể được nhóm lại.
        sent_second = (
            notification.created_at.replace(
                microsecond=0
            )
        )

        # Khóa dùng để nhóm thông báo
        group_key = (
            notification.class_group_id,
            notification.title,
            notification.message,
            sent_second,
        )

        # Nếu nhóm chưa tồn tại thì tạo mới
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

        # Lấy nhóm tương ứng
        group = legacy_groups[group_key]

        # Đếm số học viên duy nhất
        group["recipient_ids"].add(
            notification.recipient_id
        )

        # Cập nhật ID mới nhất
        group["sort_id"] = max(
            group["sort_id"],
            notification.pk,
        )

    # ======================================
    # 8. ĐƯA THÔNG BÁO CŨ VÀO LỊCH SỬ
    # ======================================

    for group in legacy_groups.values():

        history.append({
            "batch_id": None,
            "class_name": (
                group["class_name"]
            ),
            "course_title": (
                group["course_title"]
            ),
            "title": group["title"],
            "message": group["message"],
            "recipient_count": len(
                group["recipient_ids"]
            ),
            "sent_at": group["sent_at"],
            "sort_id": group["sort_id"],
            "is_legacy": True,
        })

    # ======================================
    # 9. SẮP XẾP THÔNG BÁO MỚI NHẤT TRƯỚC
    # ======================================

    history.sort(
        key=lambda item: (
            item["sent_at"],
            item["sort_id"],
        ),
        reverse=True,
    )

    # ======================================
    # 10. PHÂN TRANG LỊCH SỬ
    # ======================================
    # Mỗi trang hiển thị 10 thông báo

    paginator = Paginator(
        history,
        10,
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    # ======================================
    # 11. HIỂN THỊ GIAO DIỆN
    # ======================================

    return render(
        request,
        "accounts/lich_su_thong_bao.html",
        {
            "classes": classes,
            "selected_class_id": class_id,
            "page_obj": page_obj,
            "total_batches": len(history),
        },
    )
