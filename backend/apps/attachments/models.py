import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.findings.models import Vulnerability


class AttachmentSection(models.TextChoices):
    POC = "poc", "PoC"
    RETEST_EVIDENCE = "retest_evidence", "Bằng chứng retest"
    GENERAL = "general", "Tệp chung"


INLINE_IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/gif", "image/webp"})


def storage_key(instance, filename):
    # The original file name is kept in `file_name`; the stored key never reuses user input.
    return f"vulns/{instance.vulnerability_id}/{uuid.uuid4().hex}"


class Attachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    file_name = models.CharField(max_length=255)
    file = models.FileField(upload_to=storage_key, max_length=255, db_column="storage_key")
    mime_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    section = models.CharField(max_length=20, choices=AttachmentSection.choices, default=AttachmentSection.POC)
    is_inline = models.BooleanField(default=False, help_text="Image embedded in Markdown content.")
    created_at = models.DateTimeField(default=timezone.now)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "attachments"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(section__in=AttachmentSection.values), name="chk_attachments_section"),
        ]
        indexes = [models.Index(fields=["vulnerability", "deleted_at"], name="idx_attachments_vuln")]

    def __str__(self):
        return self.file_name

    @property
    def is_image(self):
        return self.mime_type in INLINE_IMAGE_TYPES

    @property
    def content_url(self):
        return f"/attachments/{self.id}/content"
