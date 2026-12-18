import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.applications.models import Application
from apps.engagements.models import Engagement


class VulnStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    NEW = "new", "New"
    IN_PROGRESS = "in_progress", "In progress"
    IN_REVIEW = "in_review", "In review"
    FIXED = "fixed", "Fixed"
    WONT_FIX = "wont_fix", "Won't fix"


CLOSED_STATUSES = frozenset({VulnStatus.FIXED, VulnStatus.WONT_FIX})
# DEC-09: closing needs a note; that note becomes the Final comment.
CLOSING_NOTE_REQUIRED = "Nhập ghi chú kết luận khi chuyển sang Fixed hoặc Won't fix."
OPEN_PUBLISHED_STATUSES = frozenset({VulnStatus.NEW, VulnStatus.IN_PROGRESS, VulnStatus.IN_REVIEW})
# Order used for sorting and the progress track (review E-10).
STATUS_ORDER = [s.value for s in VulnStatus]

# Maintainer transitions (access-control.md "Chuyển trạng thái").
MAINTAINER_TRANSITIONS = frozenset({
    (VulnStatus.NEW, VulnStatus.IN_PROGRESS),
    (VulnStatus.IN_PROGRESS, VulnStatus.IN_REVIEW),
})


class Severity(models.TextChoices):
    CRITICAL = "critical", "Critical"
    HIGH = "high", "High"
    MEDIUM = "medium", "Medium"
    LOW = "low", "Low"
    INFO = "info", "Info"


SEVERITY_ORDER = [s.value for s in Severity]
# Suggested remediation window in days (review D-10); only pre-fills the assignment form.
SLA_DAYS = {"critical": 7, "high": 30, "medium": 60, "low": 90, "info": 180}


class Tag(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50)
    color_hex = models.CharField(max_length=7, default="#64748b")

    class Meta:
        db_table = "tags"
        ordering = [Lower("name")]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uq_tags_name_lower"),
            models.CheckConstraint(condition=Q(color_hex__regex=r"^#[0-9A-Fa-f]{6}$"), name="chk_tags_color_hex"),
        ]

    def __str__(self):
        return self.name


class Vulnerability(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vuln_code = models.CharField(max_length=30, unique=True)
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name="vulnerabilities")
    # The composite FK (engagement_id, application_id) -> engagements(id, application_id)
    # ON DELETE SET NULL (engagement_id) is created with RunSQL in migration 0002.
    engagement = models.ForeignKey(
        Engagement, on_delete=models.DO_NOTHING, db_constraint=False, null=True, blank=True,
        related_name="vulnerabilities", db_index=False,  # covered by idx_vulns_engagement below
    )

    title = models.CharField(max_length=300)
    status = models.CharField(max_length=20, choices=VulnStatus.choices, default=VulnStatus.DRAFT)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    cvss_score = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    cvss_vector = models.CharField(max_length=150, blank=True, default="")

    affected_assets = models.JSONField(default=list, blank=True)
    description = models.TextField()
    technical_details = models.TextField(blank=True, default="")
    poc = models.TextField(blank=True, default="")
    impact = models.TextField(blank=True, default="")
    recommendation = models.TextField(blank=True, default="")
    final_comment = models.TextField(blank=True, default="")

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_vulns"
    )
    due_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)
    fixed_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    revision = models.PositiveIntegerField(default=1)

    tags = models.ManyToManyField(Tag, through="VulnerabilityTag", related_name="vulnerabilities", blank=True)

    class Meta:
        db_table = "vulnerabilities"
        ordering = ["-updated_at", "id"]
        verbose_name_plural = "vulnerabilities"
        constraints = [
            models.CheckConstraint(
                condition=Q(cvss_score__isnull=True) | (Q(cvss_score__gte=0) & Q(cvss_score__lte=10)),
                name="chk_vulnerabilities_cvss_range",
            ),
            models.CheckConstraint(condition=Q(status__in=VulnStatus.values), name="chk_vulnerabilities_status"),
            models.CheckConstraint(condition=Q(severity__in=Severity.values), name="chk_vulnerabilities_severity"),
        ]
        indexes = [
            models.Index(fields=["application", "status"], name="idx_vulns_app_status"),
            models.Index(fields=["engagement"], name="idx_vulns_engagement"),
            models.Index(fields=["severity"], name="idx_vulns_severity"),
            models.Index(fields=["assigned_to"], name="idx_vulns_assigned"),
            models.Index(fields=["due_date"], name="idx_vulns_due_date"),
        ]

    def __str__(self):
        return f"{self.vuln_code} {self.title}"

    @property
    def is_draft(self):
        return self.status == VulnStatus.DRAFT

    @property
    def is_closed(self):
        return self.status in CLOSED_STATUSES

    @property
    def is_overdue(self):
        return bool(
            self.due_date and self.status in OPEN_PUBLISHED_STATUSES and self.due_date < timezone.now()
        )

    @property
    def track_step(self):
        """Index on the four-step progress track New → In progress → In review → Done."""
        return {
            VulnStatus.DRAFT: 0, VulnStatus.NEW: 0, VulnStatus.IN_PROGRESS: 1,
            VulnStatus.IN_REVIEW: 2, VulnStatus.FIXED: 3, VulnStatus.WONT_FIX: 3,
        }[self.status]


class VulnerabilityTag(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE)
    tag = models.ForeignKey(Tag, on_delete=models.CASCADE)

    class Meta:
        db_table = "vulnerability_tags"
        constraints = [models.UniqueConstraint(fields=["vulnerability", "tag"], name="uq_vulnerability_tags")]


class VulnComment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name="comments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    content = models.TextField()
    is_edit = models.BooleanField(default=False)
    # Internal comments are never shown to developers (review B-02, DEC-03).
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "vuln_comments"
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["vulnerability", "created_at"], name="idx_comments_vuln")]


class VulnStatusLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vulnerability = models.ForeignKey(Vulnerability, on_delete=models.CASCADE, related_name="status_logs")
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    old_status = models.CharField(max_length=20, choices=VulnStatus.choices, null=True, blank=True)
    new_status = models.CharField(max_length=20, choices=VulnStatus.choices)
    note = models.TextField(blank=True, default="")
    changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "vuln_status_logs"
        ordering = ["changed_at", "id"]
        indexes = [models.Index(fields=["vulnerability", "changed_at"], name="idx_status_logs_vuln")]
