from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.applications.models import Application, RecordStatus
from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import AppAccess

from .models import Engagement

FIELDS = ("name", "scope", "start_date", "end_date", "final_comment")


def _validate_dates(data):
    if data.get("end_date") and data["end_date"] < data["start_date"]:
        raise BusinessRuleError("Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.", field="end_date")


def create_engagement(actor, application_id, data, request=None):
    _validate_dates(data)
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if not AppAccess(actor, app).can_manage_engagements:
            raise PermissionDenied
        engagement = Engagement.objects.create(application=app, created_by=actor, **{f: data[f] for f in FIELDS})
        record(actor, "engagement.create", engagement, request=request, details={"application": app.app_code})
    return engagement


def update_engagement(actor, engagement_id, data, request=None):
    """The application is fixed after creation (engagement-details.md)."""
    _validate_dates(data)
    with transaction.atomic():
        app_id = Engagement.objects.values_list("application_id", flat=True).get(pk=engagement_id)
        app = Application.objects.select_for_update().get(pk=app_id)
        engagement = Engagement.objects.select_for_update().get(pk=engagement_id)
        if not AppAccess(actor, app).can_manage_engagements:
            raise PermissionDenied
        if engagement.status != RecordStatus.ACTIVE and not actor.is_admin:
            raise PermissionDenied
        changed = [f for f in FIELDS if getattr(engagement, f) != data[f]]
        for f in changed:
            setattr(engagement, f, data[f])
        if changed:
            engagement.save()
            record(actor, "engagement.update", engagement, request=request, details={"fields": changed})
    return engagement


def set_engagement_status(actor, engagement_id, status, request=None):
    if not actor.is_admin:
        raise PermissionDenied
    with transaction.atomic():
        engagement = Engagement.objects.select_for_update().get(pk=engagement_id)
        if engagement.status != status:
            engagement.status = status
            engagement.save(update_fields=["status", "updated_at"])
            action = "engagement.archive" if status == RecordStatus.ARCHIVED else "engagement.restore"
            record(actor, action, engagement, request=request)
    return engagement
