import hashlib
import logging
import os
import re

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError
from apps.findings.services import _lock_vulnerability, _reload_actor

from .models import INLINE_IMAGE_TYPES, Attachment, AttachmentSection

log = logging.getLogger(__name__)

ALLOWED_LABEL = "PNG, JPEG, GIF, WebP, PDF, ZIP, MP4 hoặc tệp văn bản (TXT, LOG, JSON, XML, HTTP request)"


def sniff(head):
    """Detect the real type from the file signature; never trust the client's MIME or extension."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    if head.startswith(b"PK\x03\x04"):
        return "application/zip"
    if head[4:8] == b"ftyp":
        return "video/mp4"
    if b"\x00" not in head:
        try:
            head.decode("utf-8")
            return "text/plain"
        except UnicodeDecodeError:
            # A multi-byte character may be cut at the sample boundary.
            try:
                head[:-3].decode("utf-8")
                return "text/plain"
            except UnicodeDecodeError:
                return None
    return None


def clean_file_name(name):
    name = os.path.basename(name or "").strip()
    name = re.sub(r"[\x00-\x1f\x7f\"\\/]", "_", name)
    return (name or "tep-dinh-kem")[:255]


def upload(actor, vuln_id, uploaded, *, section=AttachmentSection.POC, inline=False, request=None):
    if uploaded is None:
        raise BusinessRuleError("Chọn tệp để tải lên.", field="file")
    if uploaded.size > settings.ATTACHMENT_MAX_BYTES:
        limit = settings.ATTACHMENT_MAX_BYTES // (1024 * 1024)
        raise BusinessRuleError(f"Tệp vượt quá giới hạn {limit} MB.", field="file")
    if uploaded.size == 0:
        raise BusinessRuleError("Tệp rỗng.", field="file")
    if section not in AttachmentSection.values:
        raise BusinessRuleError("Mục minh chứng không hợp lệ.", field="section")
    uploaded.seek(0)
    head = uploaded.read(8192)
    uploaded.seek(0)
    mime = sniff(head)
    if mime is None:
        raise BusinessRuleError(f"Định dạng tệp không được hỗ trợ. Chỉ nhận {ALLOWED_LABEL}.", field="file")
    if inline and mime not in INLINE_IMAGE_TYPES:
        raise BusinessRuleError("Ảnh chèn vào nội dung phải là PNG, JPEG, GIF hoặc WebP.", field="file")

    digest = hashlib.sha256()
    for chunk in uploaded.chunks():
        digest.update(chunk)
    uploaded.seek(0)

    stored_name = None
    try:
        with transaction.atomic():
            actor = _reload_actor(actor)
            vuln, access = _lock_vulnerability(actor, vuln_id)
            if not access.can_upload(vuln):
                raise PermissionDenied
            attachment = Attachment(
                vulnerability=vuln, uploaded_by=actor, file_name=clean_file_name(uploaded.name),
                mime_type=mime, size=uploaded.size, sha256=digest.hexdigest(),
                section=AttachmentSection.GENERAL if inline else section, is_inline=inline,
            )
            attachment.file.save("upload", uploaded, save=False)
            stored_name = attachment.file.name
            attachment.save()
            record(actor, "attachment.upload", vuln, label=vuln.vuln_code, request=request,
                   details={"file": attachment.file_name, "sha256": attachment.sha256, "inline": inline})
    except Exception:
        if stored_name:  # do not leave an orphan object when the database write fails
            try:
                Attachment.file.field.storage.delete(stored_name)
            except OSError:
                log.warning("could not remove orphan upload %s", stored_name)
        raise
    return attachment


def soft_delete(actor, attachment_id, request=None):
    with transaction.atomic():
        actor = _reload_actor(actor)
        vuln_id = Attachment.objects.filter(pk=attachment_id).values_list("vulnerability_id", flat=True).first()
        if vuln_id is None:
            raise BusinessRuleError("Không tìm thấy tệp.")
        vuln, access = _lock_vulnerability(actor, vuln_id)
        attachment = Attachment.objects.select_for_update().get(pk=attachment_id)
        if attachment.deleted_at is not None:
            return attachment
        if not access.can_delete_attachment(vuln, attachment):
            raise PermissionDenied
        attachment.deleted_at = timezone.now()
        attachment.deleted_by = actor
        attachment.save(update_fields=["deleted_at", "deleted_by"])
        record(actor, "attachment.delete", vuln, label=vuln.vuln_code, request=request,
               details={"file": attachment.file_name})
    return attachment
