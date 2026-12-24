"""Email to the assignee on assignment and new comments (DEC-35, review D-04)."""

import smtplib

from django.core import mail
from django.core.mail.backends.base import BaseEmailBackend
from django.test import TestCase, override_settings

from apps.core.exceptions import ConflictError
from apps.core.tests.factories import World, make_vuln
from apps.findings import services
from apps.findings.models import VulnStatus

SITE = "https://vulntrack.example"


class RejectingBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")


@override_settings(SITE_URL=SITE)
class NotificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.open = make_vuln(cls.w.engagement, cls.w.tester, title="SQL injection ở trang đăng nhập",
                             severity="critical")

    def refresh(self, vuln):
        vuln.refresh_from_db()
        return vuln

    def assign(self, actor, vuln, assignee, due_day=None):
        vuln = self.refresh(vuln)
        with self.captureOnCommitCallbacks(execute=True):
            services.assign(actor, vuln.pk, assignee_id=assignee.pk if assignee else None, due_day=due_day,
                            revision=vuln.revision)

    def comment(self, actor, vuln, content="Đã thử lại, vẫn khai thác được.", internal=False):
        with self.captureOnCommitCallbacks(execute=True):
            services.add_comment(actor, vuln.pk, content=content, is_internal=internal)

    def link(self, vuln):
        return f"{SITE}/vulnerabilities/{vuln.pk}/"

    # Assignment ---------------------------------------------------------------
    def test_assignment_mails_the_new_assignee_code_and_link_only(self):
        self.assign(self.w.lead, self.open, self.w.maint)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.w.maint.email])
        self.assertIn(self.open.vuln_code, message.subject)
        self.assertIn(self.link(self.open), message.body)
        for secret in ("SQL injection", "Critical", "critical", self.open.description):
            self.assertNotIn(secret, message.subject + message.body)

    def test_no_mail_when_the_assignee_does_not_change_or_is_cleared(self):
        self.assign(self.w.lead, self.w.new, self.w.maint)  # already assigned to maint: due date only
        self.assign(self.w.lead, self.w.new, None)
        self.assertEqual(mail.outbox, [])

    def test_viewer_upgraded_by_assignment_is_mailed(self):
        self.assign(self.w.lead, self.open, self.w.viewer)
        self.assertEqual([m.to for m in mail.outbox], [[self.w.viewer.email]])

    def test_draft_assignment_waits_until_the_report_is_published(self):
        self.assign(self.w.lead, self.w.draft, self.w.maint)
        self.assertEqual(mail.outbox, [])
        draft = self.refresh(self.w.draft)
        with self.captureOnCommitCallbacks(execute=True):
            services.change_status(self.w.lead, draft.pk, new_status=VulnStatus.NEW, revision=draft.revision)
        self.assertEqual([m.to for m in mail.outbox], [[self.w.maint.email]])
        self.assertIn(self.link(draft), mail.outbox[0].body)

    def test_other_status_changes_send_nothing(self):
        vuln = self.refresh(self.w.new)
        with self.captureOnCommitCallbacks(execute=True):
            services.change_status(self.w.lead, vuln.pk, new_status=VulnStatus.IN_PROGRESS, revision=vuln.revision)
        self.assertEqual(mail.outbox, [])

    def test_rolled_back_assignment_sends_nothing(self):
        vuln = self.refresh(self.open)
        with self.captureOnCommitCallbacks(execute=True), self.assertRaises(ConflictError):
            services.assign(self.w.lead, vuln.pk, assignee_id=self.w.maint.pk, due_day=None,
                            revision=vuln.revision - 1)
        self.assertEqual(mail.outbox, [])

    # Comments -----------------------------------------------------------------
    def test_public_comment_mails_the_assignee_without_its_text(self):
        self.comment(self.w.tester, self.w.new, "Payload mới: ' UNION SELECT password FROM users--")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.w.maint.email])
        self.assertIn(self.w.new.vuln_code, message.subject)
        self.assertIn(self.link(self.w.new), message.body)
        self.assertNotIn("UNION", message.subject + message.body)

    def test_comment_by_another_developer_reaches_the_assignee(self):
        self.comment(self.w.viewer, self.w.new)
        self.assertEqual([m.to for m in mail.outbox], [[self.w.maint.email]])

    def test_no_mail_for_internal_comments_own_comments_or_unassigned_reports(self):
        self.comment(self.w.lead, self.w.new, internal=True)
        self.comment(self.w.maint, self.w.new)
        self.comment(self.w.lead, self.open)
        self.assertEqual(mail.outbox, [])

    def test_no_mail_for_comments_on_a_draft(self):
        self.assign(self.w.lead, self.w.draft, self.w.maint)
        self.comment(self.w.lead, self.w.draft)
        self.assertEqual(mail.outbox, [])

    def test_no_mail_to_an_inactive_assignee(self):
        self.w.maint.is_active = False
        self.w.maint.save(update_fields=["is_active"])
        self.comment(self.w.lead, self.w.new)
        self.assertEqual(mail.outbox, [])

    # Delivery failures ----------------------------------------------------------
    def test_smtp_failure_keeps_the_change_and_logs_no_report_content(self):
        rejecting = "apps.findings.tests.test_notifications.RejectingBackend"
        with override_settings(EMAIL_BACKEND=rejecting), \
                self.assertLogs("apps.findings.notifications", "WARNING") as logs:
            self.assign(self.w.lead, self.open, self.w.maint)
        self.assertEqual(self.refresh(self.open).assigned_to, self.w.maint)
        output = "\n".join(logs.output)
        self.assertIn(str(self.open.pk), output)
        self.assertNotIn("SQL injection", output)
        self.assertNotIn(self.w.maint.email, output)
