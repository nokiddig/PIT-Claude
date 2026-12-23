from apps.core.http import client_ip

from .models import AuditEvent

ACTION_LABELS = {
    "user.create": "Tạo tài khoản",
    "user.update": "Sửa tài khoản",
    "user.role_change": "Đổi vai trò toàn cục",
    "user.deactivate": "Vô hiệu hóa tài khoản",
    "user.activate": "Kích hoạt lại tài khoản",
    "user.invite": "Gửi lời mời đặt mật khẩu",
    "user.email_change": "Đổi email",
    "membership.grant": "Cấp quyền application",
    "membership.change": "Đổi quyền application",
    "membership.revoke": "Thu hồi quyền application",
    "application.create": "Tạo application",
    "application.update": "Sửa application",
    "application.archive": "Lưu trữ application",
    "application.restore": "Khôi phục application",
    "engagement.create": "Tạo engagement",
    "engagement.update": "Sửa engagement",
    "engagement.archive": "Lưu trữ engagement",
    "engagement.restore": "Khôi phục engagement",
    "engagement.export": "Xuất Excel",
    "vulnerability.assign": "Phân công xử lý",
    "vulnerability.export": "Xuất Excel danh sách",
    "attachment.upload": "Tải lên minh chứng",
    "attachment.delete": "Gỡ minh chứng",
    "tag.update": "Sửa tag",
    "tag.delete": "Xóa tag",
}


def record(actor, action, obj=None, *, label="", details=None, request=None, object_type=None):
    """Write an audit event. Call inside the same transaction as the change it describes."""
    ip = None
    if request is not None:
        ip = client_ip(request)
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        object_type=object_type or (obj._meta.model_name if obj is not None else ""),
        object_id=getattr(obj, "pk", None),
        object_label=(label or (str(obj) if obj is not None else ""))[:255],
        details=details or {},
        ip_address=ip,
    )
