import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.applications.models import Application, RecordStatus


class Engagement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name="engagements")
    name = models.CharField(max_length=200)
    scope = models.TextField(blank=True, default="")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    final_comment = models.TextField(blank=True, default="")
    status = models.CharField(max_length=10, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "engagements"
        ordering = ["-start_date", "-created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")), name="chk_engagements_dates"
            ),
            models.UniqueConstraint(fields=["id", "application"], name="uq_engagements_id_application"),
            models.CheckConstraint(condition=Q(status__in=RecordStatus.values), name="chk_engagements_status"),
        ]
        indexes = [models.Index(fields=["application", "status"], name="idx_engagements_app_status")]

    def __str__(self):
        return self.name

    @property
    def is_active(self):
        return self.status == RecordStatus.ACTIVE

    @property
    def phase(self):
        """Derived lifecycle (review D-05): upcoming / running / finished."""
        today = timezone.localdate()
        if self.start_date > today:
            return "upcoming"
        if self.end_date and self.end_date < today:
            return "finished"
        return "running"

    @property
    def phase_label(self):
        return {"upcoming": "Sắp diễn ra", "running": "Đang diễn ra", "finished": "Đã kết thúc"}[self.phase]
