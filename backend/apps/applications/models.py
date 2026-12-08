import uuid

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

app_code_validator = RegexValidator(
    regex=r"^[A-Z0-9][A-Z0-9_-]{1,19}$",
    message="Mã application gồm 2–20 ký tự in hoa, số, gạch dưới hoặc gạch ngang.",
)


class Criticality(models.TextChoices):
    TIER1 = "tier1", "Tier 1 · Rất quan trọng"
    TIER2 = "tier2", "Tier 2 · Quan trọng"
    TIER3 = "tier3", "Tier 3 · Thấp"


class RecordStatus(models.TextChoices):
    ACTIVE = "active", "Đang hoạt động"
    ARCHIVED = "archived", "Đã lưu trữ"


class AppRole(models.TextChoices):
    OWNER = "owner", "Đầu mối (owner)"
    LEAD = "lead", "Lead"
    PENTESTER = "pentester", "Pentester"
    DEV_MAINTAINER = "dev_maintainer", "Developer · Maintainer"
    DEV_VIEWER = "dev_viewer", "Developer · Viewer"


WORK_ROLES = frozenset({AppRole.LEAD, AppRole.PENTESTER, AppRole.DEV_MAINTAINER, AppRole.DEV_VIEWER})
DEVELOPER_ROLES = frozenset({AppRole.DEV_MAINTAINER, AppRole.DEV_VIEWER})

# Which work role a global role may hold on an application (DEC-01).
COMPATIBLE_WORK_ROLES = {
    "admin": frozenset(),
    "lead": frozenset({AppRole.LEAD}),
    "pentester": frozenset({AppRole.PENTESTER}),
    "developer": DEVELOPER_ROLES,
}


class Application(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    app_code = models.CharField(max_length=20, unique=True, validators=[app_code_validator])
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    owner_team = models.CharField(max_length=150, blank=True, default="")
    criticality = models.CharField(max_length=10, choices=Criticality.choices, default=Criticality.TIER2)
    status = models.CharField(max_length=10, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    vuln_seq = models.PositiveIntegerField(default=0, help_text="Last sequence used for vuln_code.")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "applications"
        ordering = ["app_code"]
        constraints = [
            models.CheckConstraint(condition=Q(criticality__in=Criticality.values),
                                   name="chk_applications_criticality"),
            models.CheckConstraint(condition=Q(status__in=RecordStatus.values), name="chk_applications_status"),
        ]

    def __str__(self):
        return f"{self.app_code} · {self.name}"

    @property
    def is_active(self):
        return self.status == RecordStatus.ACTIVE


class ApplicationMember(models.Model):
    """Membership. Surrogate UUID key replaces the composite PK (review 02, D-08)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships")
    app_role = models.CharField(max_length=20, choices=AppRole.choices, default=AppRole.DEV_VIEWER)
    assigned_at = models.DateTimeField(default=timezone.now)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "application_members"
        ordering = ["application__app_code", "user__full_name"]
        constraints = [
            models.UniqueConstraint(fields=["application", "user", "app_role"], name="uq_app_members_role"),
            models.UniqueConstraint(
                fields=["application", "user"],
                condition=~Q(app_role=AppRole.OWNER),
                name="idx_app_members_one_work_role",
            ),
            models.CheckConstraint(condition=Q(app_role__in=AppRole.values), name="chk_app_members_role"),
        ]
        indexes = [models.Index(fields=["user", "application"], name="idx_app_members_user")]

    def __str__(self):
        return f"{self.user_id} @ {self.application_id} ({self.app_role})"
