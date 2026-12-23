"""Vulnerability write operations. Every function re-checks permissions inside its transaction."""

import datetime as dt

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.utils import timezone

from apps.accounts.models import GlobalRole, User
from apps.applications.models import Application, ApplicationMember, AppRole, RecordStatus
from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.markdown import attachment_ids
from apps.core.permissions import AppAccess
from apps.engagements.models import Engagement

from . import notifications
from .models import CLOSED_STATUSES, CLOSING_NOTE_REQUIRED, Tag, VulnComment, Vulnerability, VulnStatus, VulnStatusLog

CONTENT_FIELDS = ("description", "technical_details", "poc", "impact", "recommendation")


def _reload_actor(actor):
    user = User.objects.select_for_update().get(pk=actor.pk)
    if not user.is_active:
        raise PermissionDenied
    return user


def _lock_vulnerability(actor, vuln_id):
    """Lock in the standard order (application before vulnerability) and rebuild access."""
    app_id = Vulnerability.objects.filter(pk=vuln_id).values_list("application_id", flat=True).first()
    if app_id is None:
        raise Http404
    application = Application.objects.select_for_update().get(pk=app_id)
    vuln = Vulnerability.objects.select_for_update().get(pk=vuln_id)
    access = AppAccess(actor, application)
    if not access.can_view_vuln(vuln):
        raise Http404
    return vuln, access


def _check_revision(vuln, revision):
    if revision is None or int(revision) != vuln.revision:
        raise ConflictError()


def _touch(vuln):
    vuln.revision += 1
    vuln.updated_at = timezone.now()


def resolve_tags(tag_ids, new_tag_names):
    """Existing tags by id plus new names; a name matching an existing tag (any case) is reused."""
    tags = list(Tag.objects.filter(pk__in=tag_ids or []))
    seen = {t.name.lower() for t in tags}
    for raw in new_tag_names or []:
        name = raw.strip()[:50]
        if not name or name.lower() in seen:
            continue
        tag = Tag.objects.filter(name__iexact=name).first() or Tag.objects.create(name=name)
        tags.append(tag)
        seen.add(tag.name.lower())
    return tags


def next_vuln_code(application):
    """Caller must hold a row lock on `application`."""
    while True:
        application.vuln_seq += 1
        code = f"{application.app_code}-{application.vuln_seq:03d}"
        if not Vulnerability.objects.filter(vuln_code=code).exists():
            application.save(update_fields=["vuln_seq", "updated_at"])
            return code


def create_draft(actor, *, engagement_id, title, description, severity="medium", tag_ids=(), new_tags=()):
    with transaction.atomic():
        actor = _reload_actor(actor)
        app_id = Engagement.objects.filter(pk=engagement_id).values_list("application_id", flat=True).first()
        if app_id is None:
            raise BusinessRuleError("Chọn một engagement hợp lệ.", field="engagement")
        application = Application.objects.select_for_update().get(pk=app_id)
        engagement = Engagement.objects.select_for_update().get(pk=engagement_id)
        access = AppAccess(actor, application)
        if not access.can_view:
            raise BusinessRuleError("Chọn một engagement hợp lệ.", field="engagement")
        if engagement.status != RecordStatus.ACTIVE:
            raise BusinessRuleError("Engagement đã được lưu trữ.", field="engagement")
        if not access.can_create_vulnerability:
            raise PermissionDenied
        now = timezone.now()
        vuln = Vulnerability.objects.create(
            vuln_code=next_vuln_code(application),
            application=application,
            engagement=engagement,
            title=title.strip(),
            description=description,
            severity=severity,
            status=VulnStatus.DRAFT,
            created_by=actor,
            created_at=now,
            updated_at=now,
        )
        vuln.tags.set(resolve_tags(tag_ids, new_tags))
        VulnStatusLog.objects.create(
            vulnerability=vuln, changed_by=actor, old_status=None, new_status=VulnStatus.DRAFT, changed_at=now
        )
    return vuln


def update_report(actor, vuln_id, *, revision, data, tag_ids=(), new_tags=()):
    """Edit content fields. `data` holds title, severity, cvss_score, cvss_vector, affected_assets,
    engagement_id and the five Markdown fields."""
    with transaction.atomic():
        actor = _reload_actor(actor)
        vuln, access = _lock_vulnerability(actor, vuln_id)
        if not access.can_edit_vuln(vuln):
            raise PermissionDenied
        _check_revision(vuln, revision)

        engagement_id = data.get("engagement_id")
        if str(engagement_id or "") != str(vuln.engagement_id or ""):
            if not engagement_id:
                raise BusinessRuleError("Báo cáo phải gắn một engagement.", field="engagement")
            engagement = Engagement.objects.filter(pk=engagement_id, application_id=vuln.application_id).first()
            if engagement is None:
                raise BusinessRuleError("Engagement phải thuộc cùng application.", field="engagement")
            if engagement.status != RecordStatus.ACTIVE:
                raise BusinessRuleError("Không thể chuyển sang engagement đã lưu trữ.", field="engagement")
            vuln.engagement = engagement

        referenced = attachment_ids(*(data.get(f, "") for f in CONTENT_FIELDS))
        if referenced:
            own = {str(i) for i in vuln.attachments.filter(deleted_at__isnull=True).values_list("id", flat=True)}
            foreign = referenced - own
            if foreign:
                raise BusinessRuleError(
                    "Nội dung tham chiếu ảnh không thuộc báo cáo này hoặc đã bị gỡ.", field="description"
                )

        vuln.title = data["title"].strip()
        vuln.severity = data["severity"]
        vuln.cvss_score = data.get("cvss_score")
        vuln.cvss_vector = data.get("cvss_vector", "")
        vuln.affected_assets = data.get("affected_assets", [])
        for field in CONTENT_FIELDS:
            setattr(vuln, field, data.get(field, ""))
        _touch(vuln)
        vuln.save()
        vuln.tags.set(resolve_tags(tag_ids, new_tags))
    return vuln


def change_status(actor, vuln_id, *, new_status, revision, note=""):
    """Move a report to another status. Closing requires `note`, which becomes the Final comment (DEC-09)."""
    with transaction.atomic():
        actor = _reload_actor(actor)
        vuln, access = _lock_vulnerability(actor, vuln_id)
        _check_revision(vuln, revision)
        if new_status not in VulnStatus.values or new_status == vuln.status:
            raise BusinessRuleError("Chọn trạng thái khác trạng thái hiện tại.", field="status")
        if new_status not in access.status_targets(vuln):
            raise PermissionDenied

        now = timezone.now()
        old_status = vuln.status
        note = (note or "").strip()
        if new_status in CLOSED_STATUSES:
            if not note:
                raise BusinessRuleError(CLOSING_NOTE_REQUIRED, field="note")
            vuln.final_comment = note
            vuln.closed_at = now
            vuln.fixed_at = now if new_status == VulnStatus.FIXED else None
        elif old_status in CLOSED_STATUSES:
            vuln.final_comment = ""
            vuln.fixed_at = None
            vuln.closed_at = None
        vuln.status = new_status
        _touch(vuln)
        vuln.save()
        VulnStatusLog.objects.create(
            vulnerability=vuln, changed_by=actor, old_status=old_status, new_status=new_status,
            note=note, changed_at=now,
        )
        if old_status == VulnStatus.DRAFT:  # an assignment made on the draft becomes visible only now
            notifications.notify(notifications.ASSIGNED, vuln, vuln.assigned_to, actor)
    return vuln


def due_date_from(day):
    """A due *date* means the end of that day in Vietnam time (review E-05)."""
    if day is None:
        return None
    end = dt.datetime.combine(day, dt.time(23, 59, 59))
    return timezone.make_aware(end, timezone.get_default_timezone())


def assign(actor, vuln_id, *, assignee_id, due_day, revision, request=None):
    """Set or clear the assignee (DEC-02 / review B-01).

    Candidates are developers already holding a developer membership on the application.
    Coordinators may pick a dev_viewer, who is upgraded to dev_maintainer in this transaction.
    """
    with transaction.atomic():
        actor = _reload_actor(actor)
        assignee = None
        if assignee_id:
            assignee = User.objects.select_for_update().filter(pk=assignee_id).first()
        vuln, access = _lock_vulnerability(actor, vuln_id)
        if not access.can_assign(vuln):
            raise PermissionDenied
        _check_revision(vuln, revision)

        previous = vuln.assigned_to_id
        if assignee is None and assignee_id:
            raise BusinessRuleError("Không tìm thấy người được chọn.", field="assignee")
        if assignee is not None:
            if not (assignee.is_active and assignee.is_verified and assignee.global_role == GlobalRole.DEVELOPER):
                raise BusinessRuleError(
                    "Chỉ giao cho Developer đang hoạt động và đã xác minh email.", field="assignee"
                )
            membership = (
                ApplicationMember.objects.select_for_update()
                .filter(application_id=vuln.application_id, user=assignee,
                        app_role__in=[AppRole.DEV_MAINTAINER, AppRole.DEV_VIEWER])
                .first()
            )
            if membership is None:
                raise BusinessRuleError(
                    "Người này chưa là thành viên của application. Thêm thành viên trước khi giao việc.",
                    field="assignee",
                )
            if membership.app_role == AppRole.DEV_VIEWER:
                if not access.is_coordinator:
                    raise BusinessRuleError(
                        "Pentester chỉ giao cho Developer Maintainer. Nhờ Lead/Admin nâng quyền.", field="assignee"
                    )
                membership.app_role = AppRole.DEV_MAINTAINER
                membership.save(update_fields=["app_role"])
                record(actor, "membership.change", vuln.application, request=request,
                       details={"user": assignee.username, "from": "dev_viewer", "to": "dev_maintainer",
                                "reason": f"assign {vuln.vuln_code}"})
            vuln.assigned_to = assignee
            vuln.due_date = due_date_from(due_day)
        else:
            vuln.assigned_to = None
            vuln.due_date = None
        _touch(vuln)
        vuln.save()
        record(actor, "vulnerability.assign", vuln, label=vuln.vuln_code, request=request, details={
            "from": str(previous) if previous else None,
            "to": assignee.username if assignee else None,
            "due": vuln.due_date.isoformat() if vuln.due_date else None,
        })
        if assignee is not None and assignee.pk != previous:
            notifications.notify(notifications.ASSIGNED, vuln, assignee, actor)
    return vuln


def add_comment(actor, vuln_id, *, content, is_internal=False):
    content = (content or "").strip()
    if not content:
        raise BusinessRuleError("Nội dung bình luận không được để trống.", field="content")
    with transaction.atomic():
        actor = _reload_actor(actor)
        vuln, access = _lock_vulnerability(actor, vuln_id)
        if not access.can_comment(vuln):
            raise PermissionDenied
        internal = bool(is_internal) and access.can_write_internal_comment
        now = timezone.now()
        comment = VulnComment.objects.create(
            vulnerability=vuln, user=actor, content=content, is_internal=internal, created_at=now, updated_at=now
        )
        if not internal:  # internal comments never reach a developer (DEC-03)
            notifications.notify(notifications.COMMENTED, vuln, vuln.assigned_to, actor)
    return comment


def edit_comment(actor, comment_id, *, content):
    content = (content or "").strip()
    if not content:
        raise BusinessRuleError("Nội dung bình luận không được để trống.", field="content")
    vuln_id = VulnComment.objects.filter(pk=comment_id).values_list("vulnerability_id", flat=True).first()
    if vuln_id is None:
        raise Http404
    with transaction.atomic():
        # Standard lock order: user, application, vulnerability, then the comment itself.
        actor = _reload_actor(actor)
        vuln, access = _lock_vulnerability(actor, vuln_id)
        comment = VulnComment.objects.select_for_update().get(pk=comment_id)
        if comment.is_internal and not access.is_internal:
            raise Http404
        if comment.user_id != actor.pk:
            raise PermissionDenied
        comment.content = content
        comment.is_edit = True
        comment.updated_at = timezone.now()
        comment.save(update_fields=["content", "is_edit", "updated_at"])
    return comment
