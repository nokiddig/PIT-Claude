import datetime as dt

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.applications.models import ApplicationMember
from apps.audit.models import AuditEvent
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.tests.factories import World, add_member, make_comment, make_engagement, make_user
from apps.findings import services
from apps.findings.models import Tag, VulnStatus, VulnStatusLog


class CreateDraftTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_pentester_creates_numbered_draft_with_log(self):
        vuln = services.create_draft(self.w.tester, engagement_id=self.w.engagement.pk, title="  XSS ",
                                     description="Mô tả", severity="medium", new_tags=["xss", "XSS"])
        self.assertEqual(vuln.status, VulnStatus.DRAFT)
        self.assertEqual(vuln.title, "XSS")
        self.assertEqual(vuln.vuln_code, "PAY-003")  # World already created PAY-001/002
        self.assertEqual(Tag.objects.filter(name__iexact="xss").count(), 1)
        log = VulnStatusLog.objects.get(vulnerability=vuln)
        self.assertIsNone(log.old_status)

    def test_developer_and_outsider_cannot_create(self):
        with self.assertRaises(PermissionDenied):
            services.create_draft(self.w.maint, engagement_id=self.w.engagement.pk, title="x", description="y")
        with self.assertRaises(BusinessRuleError):
            services.create_draft(self.w.tester_out, engagement_id=self.w.engagement.pk, title="x", description="y")

    def test_archived_engagement_rejected(self):
        archived = make_engagement(self.w.app, status="archived")
        with self.assertRaises(BusinessRuleError):
            services.create_draft(self.w.tester, engagement_id=archived.pk, title="x", description="y")


class ChangeStatusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def change(self, user, vuln, status, **kw):
        vuln.refresh_from_db()
        return services.change_status(user, vuln.pk, new_status=status, revision=vuln.revision, **kw)

    def test_stale_revision_is_a_conflict(self):
        with self.assertRaises(ConflictError):
            services.change_status(self.w.tester, self.w.new.pk, new_status="in_progress",
                                   revision=self.w.new.revision + 1)

    def test_closing_requires_a_note_that_becomes_the_final_comment(self):
        # DEC-09: one note field; when closing it is mandatory and is the report's conclusion.
        with self.assertRaises(BusinessRuleError) as caught:
            self.change(self.w.tester, self.w.new, VulnStatus.FIXED, note="  ")
        self.assertEqual(caught.exception.field, "note")
        vuln = self.change(self.w.tester, self.w.new, VulnStatus.FIXED, note=" Retest đạt ")
        self.assertEqual(vuln.final_comment, "Retest đạt")
        self.assertIsNotNone(vuln.closed_at)
        self.assertIsNotNone(vuln.fixed_at)
        self.assertEqual(vuln.status_logs.last().note, "Retest đạt")

    def test_note_is_optional_when_not_closing(self):
        vuln = self.change(self.w.maint, self.w.new, VulnStatus.IN_PROGRESS)
        self.assertEqual((vuln.final_comment, vuln.status_logs.last().note), ("", ""))

    def test_reopening_clears_closure(self):
        self.change(self.w.tester, self.w.new, VulnStatus.WONT_FIX, note="Chấp nhận rủi ro")
        vuln = self.change(self.w.lead, self.w.new, VulnStatus.IN_PROGRESS)
        self.assertEqual(vuln.final_comment, "")
        self.assertIsNone(vuln.closed_at)

    def test_each_change_bumps_revision_and_logs(self):
        before = self.w.new.revision
        vuln = self.change(self.w.maint, self.w.new, VulnStatus.IN_PROGRESS)
        self.assertEqual(vuln.revision, before + 1)
        self.assertEqual(vuln.status_logs.last().new_status, VulnStatus.IN_PROGRESS)

    def test_maintainer_cannot_skip_to_fixed(self):
        with self.assertRaises(PermissionDenied):
            self.change(self.w.maint, self.w.new, VulnStatus.FIXED, note="xong")

    def test_developer_cannot_reach_a_draft(self):
        with self.assertRaises(Http404):
            self.change(self.w.maint, self.w.draft, VulnStatus.NEW)


class AssignTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def assign(self, actor, assignee, due=None):
        self.w.new.refresh_from_db()
        return services.assign(actor, self.w.new.pk, assignee_id=assignee.pk if assignee else None,
                               due_day=due, revision=self.w.new.revision)

    def test_due_date_is_end_of_day_in_vietnam(self):
        day = timezone.localdate() + dt.timedelta(days=7)
        vuln = self.assign(self.w.tester, self.w.maint, day)
        local = timezone.localtime(vuln.due_date)
        self.assertEqual((local.date(), local.hour, local.minute), (day, 23, 59))

    def test_lead_assigning_viewer_upgrades_membership_with_audit(self):
        self.assign(self.w.lead, self.w.viewer)
        role = ApplicationMember.objects.get(application=self.w.app, user=self.w.viewer).app_role
        self.assertEqual(role, "dev_maintainer")
        self.assertTrue(AuditEvent.objects.filter(action="membership.change").exists())
        self.assertTrue(AuditEvent.objects.filter(action="vulnerability.assign").exists())

    def test_pentester_cannot_assign_viewer(self):
        with self.assertRaises(BusinessRuleError):
            self.assign(self.w.tester, self.w.viewer)

    def test_developer_without_membership_is_rejected_b01(self):
        with self.assertRaises(BusinessRuleError):
            self.assign(self.w.lead, self.w.dev_out)
        self.assertFalse(ApplicationMember.objects.filter(user=self.w.dev_out).exists())

    def test_non_developer_and_inactive_rejected(self):
        with self.assertRaises(BusinessRuleError):
            self.assign(self.w.lead, self.w.tester)
        inactive = make_user("developer", active=False)
        add_member(self.w.app, inactive, "dev_maintainer")
        with self.assertRaises(BusinessRuleError):
            self.assign(self.w.lead, inactive)

    def test_unassign_clears_due_date(self):
        self.assign(self.w.lead, self.w.maint, timezone.localdate())
        vuln = self.assign(self.w.lead, None)
        self.assertIsNone(vuln.assigned_to)
        self.assertIsNone(vuln.due_date)

    def test_developer_cannot_assign(self):
        with self.assertRaises(PermissionDenied):
            self.assign(self.w.maint, self.w.maint)


class CommentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_developer_cannot_post_internal_comment(self):
        comment = services.add_comment(self.w.maint, self.w.new.pk, content="Đã xem", is_internal=True)
        self.assertFalse(comment.is_internal)

    def test_internal_member_can_post_internal_comment(self):
        comment = services.add_comment(self.w.tester, self.w.new.pk, content="Nội bộ", is_internal=True)
        self.assertTrue(comment.is_internal)

    def test_blank_comment_rejected(self):
        with self.assertRaises(BusinessRuleError):
            services.add_comment(self.w.tester, self.w.new.pk, content="   ")

    def test_only_author_edits_and_edit_is_marked(self):
        comment = make_comment(self.w.new, self.w.maint)
        with self.assertRaises(PermissionDenied):
            services.edit_comment(self.w.tester, comment.pk, content="sửa")
        edited = services.edit_comment(self.w.maint, comment.pk, content="đã sửa")
        self.assertTrue(edited.is_edit)

    def test_developer_cannot_edit_hidden_internal_comment(self):
        comment = make_comment(self.w.new, self.w.maint, internal=True)
        with self.assertRaises(Http404):
            services.edit_comment(self.w.maint, comment.pk, content="x")

    def test_deactivated_author_cannot_edit(self):
        # The request still carries the old, active user object; the service must re-read the account.
        comment = make_comment(self.w.new, self.w.maint)
        User.objects.filter(pk=self.w.maint.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            services.edit_comment(self.w.maint, comment.pk, content="x")
        comment.refresh_from_db()
        self.assertFalse(comment.is_edit)
