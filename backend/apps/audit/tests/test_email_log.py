"""Email log for admins (DEC-36): every outgoing message, bodies of notification emails only."""

import smtplib

from django.core import mail
from django.core.mail import EmailMessage, send_mail
from django.core.mail.backends.base import BaseEmailBackend
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts import emails as account_emails
from apps.audit.models import EmailLog
from apps.core.tests.factories import World, make_vuln
from apps.findings import services

LOGGING = "apps.audit.email_backend.LoggingEmailBackend"
LOCMEM = "django.core.mail.backends.locmem.EmailBackend"
FAILING = "apps.audit.tests.test_email_log.FailingBackend"
HOST = {"HTTP_HOST": "localhost"}


class FailingBackend(BaseEmailBackend):
    """Gmail refusing the recipient; the error message carries the address."""

    def send_messages(self, email_messages):
        raise smtplib.SMTPRecipientsRefused({"dev@example.com": (550, b"No such user")})


@override_settings(EMAIL_BACKEND=LOGGING, EMAIL_INNER_BACKEND=LOCMEM, SITE_URL="https://vulntrack.example")
class EmailLogBackendTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def comment_on_assigned_report(self):
        with self.captureOnCommitCallbacks(execute=True):
            services.add_comment(self.w.lead, self.w.new.pk, content="Đã thử lại.")

    def test_notification_row_keeps_its_code_and_link_body(self):
        self.comment_on_assigned_report()
        self.assertEqual(len(mail.outbox), 1)
        row = EmailLog.objects.get()
        self.assertEqual((row.kind, row.status, row.error), ("commented", "sent", ""))
        self.assertEqual(row.to_address, self.w.maint.email)
        self.assertEqual(row.subject, mail.outbox[0].subject)
        self.assertEqual(row.body, mail.outbox[0].body)
        self.assertIn(self.w.new.vuln_code, row.subject)

    def test_assignment_row_has_the_assigned_kind(self):
        vuln = make_vuln(self.w.engagement, self.w.tester)
        with self.captureOnCommitCallbacks(execute=True):
            services.assign(self.w.lead, vuln.pk, assignee_id=self.w.maint.pk, due_day=None,
                            revision=vuln.revision)
        self.assertEqual(EmailLog.objects.get().kind, "assigned")

    def test_account_emails_never_store_their_body(self):
        account_emails.send_verification(self.w.maint)
        row = EmailLog.objects.get()
        self.assertEqual((row.kind, row.status, row.body), ("account", "sent", ""))
        self.assertEqual(row.subject, mail.outbox[0].subject)
        link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("https://vulntrack.example"))
        self.assertNotIn(link, f"{row.subject} {row.to_address} {row.error}")

    def test_django_password_reset_email_is_logged_without_body(self):
        response = self.client.post(reverse("accounts:password_reset"), {"email": self.w.maint.email}, **HOST)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        row = EmailLog.objects.get()
        self.assertEqual((row.kind, row.body, row.to_address), ("account", "", self.w.maint.email))

    def test_unknown_kind_is_treated_as_an_account_email(self):
        message = EmailMessage("Tiêu đề", "nội dung bí mật", to=["x@example.com"])
        message.log_kind = "something-else"
        message.send()
        row = EmailLog.objects.get()
        self.assertEqual((row.kind, row.body), ("account", ""))

    def test_failure_is_logged_without_the_address_and_raised_again(self):
        with override_settings(EMAIL_INNER_BACKEND=FAILING), self.assertRaises(smtplib.SMTPRecipientsRefused):
            send_mail("Vulntrack · thử", "nội dung", None, ["dev@example.com"])
        row = EmailLog.objects.get()
        self.assertEqual(row.status, "failed")
        self.assertEqual(row.error, "SMTPRecipientsRefused")
        self.assertEqual(row.to_address, "dev@example.com")

    def test_failed_notification_keeps_the_comment_and_logs_a_failed_row(self):
        with override_settings(EMAIL_INNER_BACKEND=FAILING), self.assertLogs("apps.findings.notifications", "WARNING"):
            self.comment_on_assigned_report()
        self.assertTrue(self.w.new.comments.exists())
        row = EmailLog.objects.get()
        self.assertEqual((row.kind, row.status), ("commented", "failed"))

    def test_database_refuses_bodies_on_account_rows_and_errors_on_sent_rows(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EmailLog.objects.create(kind="account", to_address="a@example.com", subject="s", body="x", status="sent")
        with self.assertRaises(IntegrityError), transaction.atomic():
            EmailLog.objects.create(kind="assigned", to_address="a@example.com", subject="s", status="sent",
                                    error="SMTPException")
        with self.assertRaises(IntegrityError), transaction.atomic():
            EmailLog.objects.create(kind="other", to_address="a@example.com", subject="s", status="sent")


class EmailLogViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.notice = EmailLog.objects.create(
            kind="assigned", to_address="dev.a@example.com", subject="Vulntrack · PAY-001: bạn được giao xử lý",
            body="Bạn được giao xử lý báo cáo PAY-001.\nhttps://vulntrack.example/vulnerabilities/x/", status="sent",
        )
        cls.failed = EmailLog.objects.create(
            kind="account", to_address="moi@example.com", subject="Vulntrack · Lời mời tham gia", status="failed",
            error="SMTPAuthenticationError 535",
        )

    def url(self, query=""):
        return reverse("vtadmin:emails") + query

    def get(self, query=""):
        return self.client.get(self.url(query), **HOST)

    def test_four_cases(self):
        response = self.get()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))
        for user in (self.w.lead, self.w.tester, self.w.maint):
            self.client.force_login(user)
            self.assertEqual(self.get().status_code, 403, user.username)
        self.client.force_login(self.w.admin)
        response = self.get()
        self.assertContains(response, self.notice.subject)
        self.assertContains(response, self.failed.subject)
        self.assertContains(response, "SMTPAuthenticationError 535")

    def test_body_only_for_notification_rows(self):
        self.client.force_login(self.w.admin)
        response = self.get()
        self.assertContains(response, "https://vulntrack.example/vulnerabilities/x/")
        self.assertContains(response, "Không lưu nội dung email tài khoản")

    def test_filters(self):
        self.client.force_login(self.w.admin)
        response = self.get("?status=failed")
        self.assertNotContains(response, self.notice.subject)
        self.assertContains(response, self.failed.subject)
        response = self.get("?kind=assigned")
        self.assertContains(response, self.notice.subject)
        self.assertNotContains(response, self.failed.subject)
        response = self.get("?q=dev.a@")
        self.assertContains(response, self.notice.subject)
        self.assertNotContains(response, self.failed.subject)
        self.assertContains(self.get("?q=khong-co"), "Không có email phù hợp")

    def test_sidebar_link_for_admin_only(self):
        self.client.force_login(self.w.admin)
        self.assertContains(self.client.get(reverse("core:home"), **HOST), self.url())
        self.client.force_login(self.w.lead)
        self.assertNotContains(self.client.get(reverse("core:home"), **HOST), self.url())
