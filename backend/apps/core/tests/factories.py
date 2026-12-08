"""Test data builders. Tests use these instead of seed_demo so each test states what it needs."""

import datetime as dt
import itertools
import shutil
import tempfile

from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.applications.models import Application, ApplicationMember
from apps.engagements.models import Engagement
from apps.findings.models import VulnComment, Vulnerability, VulnStatus, VulnStatusLog

PASSWORD = "Mat-khau-test-123"
_seq = itertools.count(1)


def make_user(role="developer", *, username=None, verified=True, active=True, **extra):
    n = next(_seq)
    username = username or f"{role}{n}"
    user = User.objects.create_user(
        username=username, email=f"{username}@example.com", full_name=f"{role.title()} {n}", password=PASSWORD,
        global_role=role, email_verified_at=timezone.now() if verified else None, **extra,
    )
    if not active:
        user.is_active = False
        user.save(update_fields=["is_active"])
    return user


def make_app(code=None, *, status="active", **extra):
    code = code or f"APP{next(_seq)}"
    return Application.objects.create(app_code=code, name=f"Ứng dụng {code}", status=status, **extra)


def add_member(app, user, role):
    return ApplicationMember.objects.create(application=app, user=user, app_role=role)


def make_engagement(app, *, name=None, start=-5, end=5, status="active", **extra):
    today = timezone.localdate()
    return Engagement.objects.create(
        application=app, name=name or f"Đợt kiểm thử {next(_seq)}", status=status,
        start_date=today + dt.timedelta(days=start),
        end_date=today + dt.timedelta(days=end) if end is not None else None, **extra,
    )


def make_vuln(engagement, reporter, *, status=VulnStatus.NEW, severity="high", assignee=None, **extra):
    app = engagement.application
    app.vuln_seq += 1
    app.save(update_fields=["vuln_seq"])
    vuln = Vulnerability.objects.create(
        vuln_code=f"{app.app_code}-{app.vuln_seq:03d}", application=app, engagement=engagement,
        title=extra.pop("title", f"Lỗ hổng {app.vuln_seq}"), description=extra.pop("description", "Mô tả"),
        severity=severity, status=status, created_by=reporter, assigned_to=assignee, **extra,
    )
    VulnStatusLog.objects.create(vulnerability=vuln, changed_by=reporter, new_status=VulnStatus.DRAFT)
    if status != VulnStatus.DRAFT:
        VulnStatusLog.objects.create(vulnerability=vuln, changed_by=reporter, old_status=VulnStatus.DRAFT,
                                     new_status=VulnStatus.NEW)
    return vuln


def make_comment(vuln, user, content="Bình luận", *, internal=False):
    return VulnComment.objects.create(vulnerability=vuln, user=user, content=content, is_internal=internal)


class World:
    """One application with every role, plus an application nobody here belongs to.

    admin            global admin (no membership needed)
    lead             lead with a `lead` membership on `app`
    lead_out         lead without membership on `app`
    tester           pentester with a `pentester` membership on `app`
    tester_out       pentester without membership
    maint            developer, dev_maintainer on `app`
    viewer           developer, dev_viewer on `app`
    dev_out          developer without membership
    """

    def __init__(self):
        self.admin = make_user("admin")
        self.lead = make_user("lead")
        self.lead_out = make_user("lead")
        self.tester = make_user("pentester")
        self.tester_out = make_user("pentester")
        self.maint = make_user("developer")
        self.viewer = make_user("developer")
        self.dev_out = make_user("developer")
        self.app = make_app("PAY")
        self.other_app = make_app("CRM")
        add_member(self.app, self.lead, "lead")
        add_member(self.app, self.tester, "pentester")
        add_member(self.app, self.maint, "dev_maintainer")
        add_member(self.app, self.viewer, "dev_viewer")
        self.engagement = make_engagement(self.app)
        self.other_engagement = make_engagement(self.other_app)
        self.draft = make_vuln(self.engagement, self.tester, status=VulnStatus.DRAFT)
        self.new = make_vuln(self.engagement, self.tester, status=VulnStatus.NEW, assignee=self.maint)
        self.other = make_vuln(self.other_engagement, self.admin, status=VulnStatus.NEW)


class TempMediaMixin:
    """Store uploaded files in a throw-away directory instead of the real private media."""

    @classmethod
    def setUpClass(cls):
        cls._media_dir = tempfile.mkdtemp(prefix="vulntrack-test-")
        cls._media_override = override_settings(STORAGES={
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage",
                        "OPTIONS": {"location": cls._media_dir}},
            "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        })
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_dir, ignore_errors=True)
