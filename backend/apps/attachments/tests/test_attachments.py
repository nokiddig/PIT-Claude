from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.attachments import services
from apps.attachments.models import Attachment
from apps.audit.models import AuditEvent
from apps.core.exceptions import BusinessRuleError
from apps.core.management.commands.seed_demo import png_bytes
from apps.core.tests.factories import TempMediaMixin, World

HOST = {"HTTP_HOST": "localhost"}


def png(name="poc.png"):
    return SimpleUploadedFile(name, png_bytes((200, 0, 0), width=8, height=8), content_type="image/png")


class AttachmentTests(TempMediaMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_signature_decides_type_not_extension(self):
        fake = SimpleUploadedFile("shell.png", b"MZ\x90\x00\x03\x00\x00\x00binary", content_type="image/png")
        with self.assertRaises(BusinessRuleError):
            services.upload(self.w.tester, self.w.new.pk, fake)
        text = SimpleUploadedFile("note.png", b"plain text evidence", content_type="image/png")
        self.assertEqual(services.upload(self.w.tester, self.w.new.pk, text).mime_type, "text/plain")

    def test_upload_records_hash_and_audit(self):
        attachment = services.upload(self.w.tester, self.w.new.pk, png())
        self.assertEqual(len(attachment.sha256), 64)
        self.assertNotIn("poc", attachment.file.name)  # storage key never reuses the user's file name
        self.assertTrue(AuditEvent.objects.filter(action="attachment.upload").exists())

    def test_developer_cannot_upload(self):
        with self.assertRaises(PermissionDenied):
            services.upload(self.w.maint, self.w.new.pk, png())

    def test_inline_upload_must_be_image(self):
        text = SimpleUploadedFile("a.txt", b"hello", content_type="text/plain")
        with self.assertRaises(BusinessRuleError):
            services.upload(self.w.tester, self.w.new.pk, text, inline=True)

    def test_content_view_four_cases_and_headers(self):
        attachment = services.upload(self.w.tester, self.w.new.pk, png())
        url = reverse("attachments:content", args=[attachment.pk])
        self.assertEqual(self.client.get(url, **HOST).status_code, 302)
        self.client.force_login(self.w.dev_out)
        self.assertEqual(self.client.get(url, **HOST).status_code, 404)
        self.client.force_login(self.w.viewer)
        response = self.client.get(url, **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("sandbox", response["Content-Security-Policy"])
        self.assertIn("inline", response["Content-Disposition"])

    def test_text_files_are_downloaded_not_rendered(self):
        text = SimpleUploadedFile("x.html", b"<script>alert(1)</script>", content_type="text/html")
        attachment = services.upload(self.w.tester, self.w.new.pk, text)
        self.client.force_login(self.w.tester)
        response = self.client.get(reverse("attachments:content", args=[attachment.pk]), **HOST)
        self.assertEqual(response["Content-Type"], "text/plain")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_draft_evidence_hidden_from_developer(self):
        attachment = services.upload(self.w.tester, self.w.draft.pk, png())
        self.client.force_login(self.w.maint)
        url = reverse("attachments:content", args=[attachment.pk])
        self.assertEqual(self.client.get(url, **HOST).status_code, 404)

    def test_soft_delete_rules(self):
        attachment = services.upload(self.w.lead, self.w.new.pk, png())
        with self.assertRaises(PermissionDenied):
            services.soft_delete(self.w.tester, attachment.pk)  # not the uploader, not a coordinator
        services.soft_delete(self.w.lead, attachment.pk)
        attachment.refresh_from_db()
        self.assertIsNotNone(attachment.deleted_at)
        self.assertTrue(Attachment.objects.filter(pk=attachment.pk).exists())  # never hard-deleted
        self.client.force_login(self.w.lead)
        url = reverse("attachments:content", args=[attachment.pk])
        self.assertEqual(self.client.get(url, **HOST).status_code, 404)

    def test_delete_view_by_developer_is_403(self):
        attachment = services.upload(self.w.tester, self.w.new.pk, png())
        self.client.force_login(self.w.maint)
        response = self.client.post(reverse("attachments:delete", args=[attachment.pk]), **HOST)
        self.assertEqual(response.status_code, 403)
