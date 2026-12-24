import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditEvent(models.Model):
    """Append-only record of administrative and security-relevant actions."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    action = models.CharField(max_length=64)
    object_type = models.CharField(max_length=64)
    object_id = models.UUIDField(null=True, blank=True)
    object_label = models.CharField(max_length=255, blank=True, default="")
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "audit_events"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(fields=["-created_at"], name="idx_audit_created"),
            models.Index(fields=["object_type", "object_id"], name="idx_audit_object"),
        ]

    def __str__(self):
        return f"{self.action} {self.object_type}:{self.object_id}"


class EmailKind(models.TextChoices):
    ASSIGNED = "assigned", "Giao việc"
    COMMENTED = "commented", "Bình luận mới"
    ACCOUNT = "account", "Tài khoản"


# Only these carry a stored body: they hold a report code and link, nothing else (DEC-35). Account emails
# hold live password and verification links, so their body is never kept (DEC-36).
BODY_KEPT_KINDS = (EmailKind.ASSIGNED, EmailKind.COMMENTED)


class EmailStatus(models.TextChoices):
    SENT = "sent", "Đã gửi"
    FAILED = "failed", "Lỗi"


class EmailLog(models.Model):
    """One row per outgoing message, written by audit.email_backend.LoggingEmailBackend (DEC-36)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(default=timezone.now)
    kind = models.CharField(max_length=20, choices=EmailKind.choices)
    to_address = models.CharField(max_length=500)
    subject = models.CharField(max_length=255)
    body = models.TextField(blank=True, default="")
    status = models.CharField(max_length=10, choices=EmailStatus.choices)
    error = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "email_logs"
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["-created_at"], name="idx_email_logs_created")]
        constraints = [
            models.CheckConstraint(condition=models.Q(kind__in=EmailKind.values), name="ck_email_logs_kind"),
            models.CheckConstraint(condition=models.Q(status__in=EmailStatus.values), name="ck_email_logs_status"),
            models.CheckConstraint(
                condition=models.Q(kind__in=BODY_KEPT_KINDS) | models.Q(body=""),
                name="ck_email_logs_body_notifications_only",
            ),
            models.CheckConstraint(
                condition=models.Q(status=EmailStatus.FAILED) | models.Q(error=""),
                name="ck_email_logs_error_only_on_failure",
            ),
        ]

    def __str__(self):
        return f"{self.kind} {self.status} {self.created_at:%Y-%m-%d %H:%M}"
