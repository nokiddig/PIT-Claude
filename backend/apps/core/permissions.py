"""Single place that decides who can see and do what (AGENTS.md §4.1).

Reading rules
- Admin sees every *active* application. Others see active applications where they hold any membership.
- Internal roles (admin, lead, pentester) see drafts; developers see published reports only.
- Archived applications hide their whole tree. Archived engagements hide only the engagement itself.

Writing rules (access-control.md, decisions D-01/D-02)
- Coordinator: admin, or lead with a membership on the application. Coordinators also edit the
  application's details (DEC-32) and add, switch or revoke developers (DEC-33); archiving and owners
  stay admin-only.
- Tester: pentester holding app_role "pentester" on the application.
- Processing group ("nhóm xử lý") = coordinator or tester.
- Maintainer: developer holding "dev_maintainer"; may move an assigned report new→in_progress→in_review.
"""

from functools import cached_property

from django.http import Http404

from apps.accounts.models import GlobalRole, User
from apps.applications.models import DEVELOPER_ROLES, Application, ApplicationMember, AppRole, RecordStatus
from apps.engagements.models import Engagement
from apps.findings.models import MAINTAINER_TRANSITIONS, Vulnerability, VulnStatus


def _is_live(user):
    return bool(user and user.is_authenticated and user.is_active)


def member_application_ids(user):
    """Subquery of application ids where the user holds any membership."""
    return ApplicationMember.objects.filter(user_id=user.pk).values("application_id")


# ---------------------------------------------------------------------------
# Scoped querysets: every list, count, search, export and download starts here.
# ---------------------------------------------------------------------------

def visible_applications(user):
    qs = Application.objects.filter(status=RecordStatus.ACTIVE)
    if not _is_live(user):
        return qs.none()
    if user.is_admin:
        return qs
    return qs.filter(id__in=member_application_ids(user))


def visible_engagements(user):
    return Engagement.objects.filter(
        status=RecordStatus.ACTIVE,
        application_id__in=visible_applications(user).values("id"),
    ).select_related("application")


def visible_vulnerabilities(user):
    qs = Vulnerability.objects.filter(application__status=RecordStatus.ACTIVE)
    if not _is_live(user):
        return qs.none()
    if not user.is_admin:
        qs = qs.filter(application_id__in=member_application_ids(user))
        if not user.is_internal:
            qs = qs.exclude(status=VulnStatus.DRAFT)
    return qs


def can_export_vulnerability_list(user):
    """Internal roles export the Vulnerabilities list as filtered (DEC-34, review D-12)."""
    return _is_live(user) and user.is_internal


def exportable_vulnerabilities(user):
    """Rows an Excel export may hold: what the user can read, minus drafts (DEC-23, DEC-34).

    For an internal user every visible report sits on an application where AppAccess.can_export holds,
    so the list export never reaches further than the per-engagement export.
    """
    if not can_export_vulnerability_list(user):
        return Vulnerability.objects.none()
    return visible_vulnerabilities(user).exclude(status=VulnStatus.DRAFT)


def get_application_or_404(user, pk):
    app = visible_applications(user).filter(pk=pk).first()
    if app is None:
        raise Http404
    return app


def get_engagement_or_404(user, pk):
    engagement = visible_engagements(user).filter(pk=pk).first()
    if engagement is None:
        raise Http404
    return engagement


def get_vulnerability_or_404(user, pk):
    vuln = (
        visible_vulnerabilities(user)
        .select_related("application", "engagement", "created_by", "assigned_to")
        .filter(pk=pk)
        .first()
    )
    if vuln is None:
        raise Http404
    return vuln


# ---------------------------------------------------------------------------
# Per-application capabilities
# ---------------------------------------------------------------------------

class AppAccess:
    """What `user` may do on `application`. Construct per request; never cache across requests."""

    def __init__(self, user, application, roles=None):
        self.user = user
        self.application = application
        if roles is None:
            roles = (
                ApplicationMember.objects.filter(user_id=user.pk, application_id=application.pk)
                .values_list("app_role", flat=True)
                if _is_live(user)
                else []
            )
        self.roles = frozenset(roles)

    # Identity -------------------------------------------------------------
    @cached_property
    def can_view(self):
        return (
            _is_live(self.user)
            and self.application.status == RecordStatus.ACTIVE
            and (self.user.is_admin or bool(self.roles))
        )

    @property
    def is_internal(self):
        return self.can_view and self.user.is_internal

    @property
    def is_coordinator(self):
        return self.can_view and self.user.global_role in (GlobalRole.ADMIN, GlobalRole.LEAD)

    @property
    def is_tester(self):
        return self.can_view and self.user.is_pentester and AppRole.PENTESTER in self.roles

    @property
    def can_process(self):
        """Processing group: may create drafts and move reports to any other status."""
        return self.is_coordinator or self.is_tester

    @property
    def is_maintainer(self):
        return self.can_view and self.user.is_developer and AppRole.DEV_MAINTAINER in self.roles

    @property
    def work_role(self):
        return next((r for r in self.roles if r != AppRole.OWNER), None)

    @property
    def is_owner(self):
        return AppRole.OWNER in self.roles

    # Application / engagement ---------------------------------------------
    @property
    def can_edit_application(self):
        """Name, description, team and criticality (DEC-32). app_code never changes (DEC-12)."""
        return self.is_coordinator

    @property
    def can_manage_engagements(self):
        return self.is_coordinator

    @property
    def can_see_internal_engagement_fields(self):
        return self.is_internal

    @property
    def can_export(self):
        return self.is_internal

    @property
    def can_add_developer(self):
        return self.is_coordinator

    def can_manage_developer(self, member):
        """Switch Maintainer ↔ Viewer or revoke this developer membership (DEC-33, review A-08)."""
        return self.is_coordinator and member.app_role in DEVELOPER_ROLES

    @property
    def can_add_owner(self):
        return self.can_view and self.user.is_admin

    @property
    def can_create_vulnerability(self):
        return self.can_process

    # Vulnerability ---------------------------------------------------------
    def can_view_vuln(self, vuln):
        return self.can_view and (self.is_internal or vuln.status != VulnStatus.DRAFT)

    def can_edit_vuln(self, vuln):
        return self.is_coordinator or (self.is_tester and not vuln.is_closed)

    def can_assign(self, vuln):
        return self.can_process and not vuln.is_closed

    def can_upload(self, vuln):
        return self.can_process and not vuln.is_closed

    def can_delete_attachment(self, vuln, attachment):
        return self.can_upload(vuln) and (self.is_coordinator or attachment.uploaded_by_id == self.user.pk)

    def can_comment(self, vuln):
        return self.can_view_vuln(vuln)

    @property
    def can_write_internal_comment(self):
        return self.is_internal

    def status_targets(self, vuln):
        """Statuses this user may move `vuln` to, in lifecycle order."""
        if self.can_process:
            return [s for s in VulnStatus.values if s != vuln.status]
        if self.is_maintainer and vuln.assigned_to_id == self.user.pk:
            return [new for (old, new) in MAINTAINER_TRANSITIONS if old == vuln.status]
        return []

    def can_change_status(self, vuln):
        return bool(self.status_targets(vuln))


def access_for(user, application):
    return AppAccess(user, application)


def accesses_for(user, applications):
    """Build AppAccess for many applications with one membership query."""
    applications = list(applications)
    roles = {}
    if _is_live(user):
        for app_id, role in ApplicationMember.objects.filter(
            user_id=user.pk, application_id__in=[a.pk for a in applications]
        ).values_list("application_id", "app_role"):
            roles.setdefault(app_id, set()).add(role)
    return {a.pk: AppAccess(user, a, roles.get(a.pk, ())) for a in applications}


def creatable_engagements(user):
    """Active engagements where the user may create a draft (processing group)."""
    qs = visible_engagements(user)
    if user.is_admin:
        return qs
    if user.is_lead:
        return qs  # lead with any membership is a coordinator on that application
    if user.is_pentester:
        return qs.filter(
            application_id__in=ApplicationMember.objects.filter(
                user_id=user.pk, app_role=AppRole.PENTESTER
            ).values("application_id")
        )
    return qs.none()


def manageable_applications(user):
    """Active applications where the user may create/edit engagements and add developers."""
    if not _is_live(user) or user.global_role not in (GlobalRole.ADMIN, GlobalRole.LEAD):
        return Application.objects.none()
    return visible_applications(user)


# ---------------------------------------------------------------------------
# Assignment and people
# ---------------------------------------------------------------------------

def assignment_candidates(access):
    """Developers who may receive the report (DEC-02 / review B-01).

    Only developers already holding a developer membership on the application.
    Coordinators may pick viewers (they get upgraded); testers only maintainers.
    """
    if access.is_coordinator:
        roles = [AppRole.DEV_MAINTAINER, AppRole.DEV_VIEWER]
    elif access.is_tester:
        roles = [AppRole.DEV_MAINTAINER]
    else:
        return User.objects.none()
    return (
        User.objects.filter(
            is_active=True,
            email_verified_at__isnull=False,
            global_role=GlobalRole.DEVELOPER,
            memberships__application_id=access.application.pk,
            memberships__app_role__in=roles,
        )
        .distinct()
        .order_by("full_name")
    )


def can_view_profile(viewer, target):
    """Review B-04: self, admin, or someone sharing an active application."""
    if not _is_live(viewer):
        return False
    if viewer.pk == target.pk:
        return True
    if not target.is_active or not target.is_verified:
        return False
    if viewer.is_admin:
        return True
    return ApplicationMember.objects.filter(
        user_id=target.pk,
        application__status=RecordStatus.ACTIVE,
        application_id__in=member_application_ids(viewer),
    ).exists()
