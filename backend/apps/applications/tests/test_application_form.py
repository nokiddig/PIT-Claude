"""Admin create/edit application pages (ADM-01, DEC-12: app_code is typed once and never changes)."""

import re

from django.test import TestCase
from django.urls import reverse

from apps.applications.models import Application
from apps.audit.models import AuditEvent
from apps.core.tests.factories import World

HOST = {"HTTP_HOST": "localhost"}


def payload(**overrides):
    data = {"app_code": "NEWAPP", "name": "Ứng dụng mới", "description": "", "owner_team": "Đội Core",
            "criticality": "tier1"}
    data.update(overrides)
    return data


class ApplicationCreateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()
        cls.url = reverse("vtadmin:app_create")

    def setUp(self):
        self.client.force_login(self.w.admin)

    def test_code_field_is_editable_on_create(self):
        # Regression: a new Application already has a UUID pk, which used to make the form think it was editing.
        response = self.client.get(self.url, **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].fields["app_code"].disabled)
        code_input = re.search(r'<input[^>]*name="app_code"[^>]*>', response.content.decode())
        self.assertIsNotNone(code_input)
        self.assertNotIn("disabled", code_input.group(0))

    def test_admin_creates_application_with_normalised_code(self):
        response = self.client.post(self.url, payload(app_code="  newapp "), **HOST)
        app = Application.objects.get(app_code="NEWAPP")
        self.assertRedirects(response, reverse("vtadmin:app_members", args=[app.pk]), fetch_redirect_response=False)
        self.assertEqual((app.name, app.owner_team, app.criticality), ("Ứng dụng mới", "Đội Core", "tier1"))
        self.assertTrue(AuditEvent.objects.filter(action="application.create", object_id=app.pk).exists())

    def test_duplicate_code_is_rejected_whatever_the_case(self):
        before = Application.objects.count()
        response = self.client.post(self.url, payload(app_code="pay"), **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context["form"], "app_code", "Mã application đã tồn tại.")
        self.assertEqual(Application.objects.count(), before)

    def test_invalid_code_shows_field_error_and_keeps_input(self):
        response = self.client.post(self.url, payload(app_code="X", name="Giữ lại tên"), **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].has_error("app_code"))
        self.assertContains(response, 'value="Giữ lại tên"')
        self.assertFalse(Application.objects.filter(name="Giữ lại tên").exists())

    def test_only_admin_can_create(self):
        self.client.logout()
        response = self.client.get(self.url, **HOST)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        for user in (self.w.lead, self.w.tester, self.w.maint):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url, **HOST).status_code, 403)
            self.assertEqual(self.client.post(self.url, payload(app_code="SNEAK"), **HOST).status_code, 403)
        self.assertFalse(Application.objects.filter(app_code="SNEAK").exists())


class ApplicationEditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def setUp(self):
        self.client.force_login(self.w.admin)
        self.url = reverse("vtadmin:app_edit", args=[self.w.app.pk])

    def test_code_field_is_locked_on_edit(self):
        response = self.client.get(self.url, **HOST)
        self.assertTrue(response.context["form"].fields["app_code"].disabled)

    def test_posted_code_is_ignored_on_edit(self):
        response = self.client.post(self.url, payload(app_code="HACK", name="Tên mới"), **HOST)
        self.assertRedirects(response, reverse("vtadmin:applications"), fetch_redirect_response=False)
        self.w.app.refresh_from_db()
        self.assertEqual((self.w.app.app_code, self.w.app.name), ("PAY", "Tên mới"))
