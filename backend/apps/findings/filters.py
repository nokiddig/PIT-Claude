"""One filter implementation shared by /vulnerabilities, /search and /admin/vulnerabilities (review §9)."""

import uuid

from django.db.models import Case, F, IntegerField, Q, Value, When
from django.utils import timezone

from apps.core.permissions import visible_applications, visible_engagements

from .models import OPEN_PUBLISHED_STATUSES, SEVERITY_ORDER, STATUS_ORDER, Tag, VulnerabilityTag, VulnStatus

SORTS = {
    "updated": "Cập nhật gần nhất",
    "severity": "Mức độ",
    "due": "Hạn xử lý",
    "status": "Trạng thái",
    "code": "Mã báo cáo",
}


def _uuid(value):
    try:
        return str(uuid.UUID(str(value)))
    except (TypeError, ValueError):
        return None


def severity_rank():
    return Case(*[When(severity=s, then=Value(i)) for i, s in enumerate(SEVERITY_ORDER)],
                output_field=IntegerField())


def status_rank():
    return Case(*[When(status=s, then=Value(i)) for i, s in enumerate(STATUS_ORDER)], output_field=IntegerField())


def overdue_q(now=None):
    return Q(due_date__lt=now or timezone.now(), status__in=OPEN_PUBLISHED_STATUSES)


class VulnerabilityFilter:
    def __init__(self, params, user, queryset, *, admin_mode=False):
        self.user = user
        self.admin_mode = admin_mode
        self.internal = user.is_internal
        get = params.get
        self.q = (get("q") or "").strip()[:200]
        self.application = _uuid(get("application"))
        self.engagement = _uuid(get("engagement")) if self.internal else None
        self.status = get("status") if get("status") in VulnStatus.values else ""
        if self.status == VulnStatus.DRAFT and not self.internal:
            self.status = ""
        self.severity = get("severity") if get("severity") in SEVERITY_ORDER else ""
        self.tag = _uuid(get("tag"))
        assignee = get("assignee") or ""
        if assignee in ("me", "none"):
            self.assignee = assignee
        else:
            self.assignee = _uuid(assignee) if admin_mode else ""
            self.assignee = self.assignee or ""
        self.overdue = get("overdue") == "1"
        self.sort = get("sort") if get("sort") in SORTS else "updated"
        self.queryset = self._apply(queryset)

    def params(self):
        """The applied filter and sort as query parameters, empty ones left out."""
        values = {
            "q": self.q, "application": self.application, "engagement": self.engagement, "status": self.status,
            "severity": self.severity, "tag": self.tag, "assignee": self.assignee,
            "overdue": "1" if self.overdue else "", "sort": self.sort,
        }
        return {key: value for key, value in values.items() if value}

    @property
    def is_filtered(self):
        return any([self.q, self.application, self.engagement, self.status, self.severity, self.tag,
                    self.assignee, self.overdue])

    def _apply(self, qs):
        if self.q:
            tag_match = VulnerabilityTag.objects.filter(tag__name__icontains=self.q).values("vulnerability_id")
            qs = qs.filter(Q(vuln_code__icontains=self.q) | Q(title__icontains=self.q) | Q(id__in=tag_match))
        if self.application:
            qs = qs.filter(application_id=self.application)
        if self.engagement:
            qs = qs.filter(engagement_id=self.engagement)
        if self.status:
            qs = qs.filter(status=self.status)
        if self.severity:
            qs = qs.filter(severity=self.severity)
        if self.tag:
            qs = qs.filter(id__in=VulnerabilityTag.objects.filter(tag_id=self.tag).values("vulnerability_id"))
        if self.assignee == "me":
            qs = qs.filter(assigned_to_id=self.user.pk)
        elif self.assignee == "none":
            qs = qs.filter(assigned_to__isnull=True)
        elif self.assignee:
            qs = qs.filter(assigned_to_id=self.assignee)
        if self.overdue:
            qs = qs.filter(overdue_q())

        order = []
        if self.q:
            order.append(Case(When(vuln_code__iexact=self.q, then=Value(0)), default=Value(1),
                              output_field=IntegerField()))
        if self.sort == "severity":
            order += [severity_rank(), "-updated_at"]
        elif self.sort == "due":
            order += [F("due_date").asc(nulls_last=True)]
        elif self.sort == "status":
            order += [status_rank(), "-updated_at"]  # lifecycle order, not alphabetical (review E-10)
        elif self.sort == "code":
            order += ["vuln_code"]
        else:
            order += ["-updated_at"]
        order.append("id")  # stable tie-break for pagination
        return qs.select_related("application", "engagement", "assigned_to", "created_by").order_by(*order)

    # Options for the filter form; every option list is scoped by permissions.
    def application_options(self):
        return visible_applications(self.user).only("id", "app_code", "name")

    def engagement_options(self):
        if not self.internal:
            return []
        qs = visible_engagements(self.user)
        if self.application:
            qs = qs.filter(application_id=self.application)
        return qs.only("id", "name", "application__app_code")

    def status_options(self):
        return [(v, label) for v, label in VulnStatus.choices if self.internal or v != VulnStatus.DRAFT]

    def tag_options(self):
        return Tag.objects.all()
