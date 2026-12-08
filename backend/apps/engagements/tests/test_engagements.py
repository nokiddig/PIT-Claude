from django.test import TestCase
from django.urls import reverse

from apps.core.tests.factories import World

HOST = {"HTTP_HOST": "localhost"}


class EngagementViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def form(self, **extra):
        return {"name": "Pentest mới", "start_date": "2026-01-10", "end_date": "2026-01-20", **extra}

    def test_create_four_cases(self):
        url = reverse("applications:engagement_create", args=[self.w.app.pk])
        self.assertEqual(self.client.post(url, self.form(), **HOST).status_code, 302)  # → login
        self.client.force_login(self.w.lead_out)
        self.assertEqual(self.client.post(url, self.form(), **HOST).status_code, 404)
        self.client.force_login(self.w.tester)
        self.assertEqual(self.client.post(url, self.form(), **HOST).status_code, 403)
        self.client.force_login(self.w.lead)
        response = self.client.post(url, self.form(), **HOST)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.w.app.engagements.filter(name="Pentest mới").exists())

    def test_end_before_start_rejected_and_input_kept(self):
        self.client.force_login(self.w.lead)
        url = reverse("applications:engagement_create", args=[self.w.app.pk])
        response = self.client.post(url, self.form(end_date="2026-01-01"), **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pentest mới")
        self.assertContains(response, "Ngày kết thúc phải")

    def test_developer_does_not_see_internal_fields(self):
        self.w.engagement.scope = "Phạm vi bí mật"
        self.w.engagement.save(update_fields=["scope"])
        self.client.force_login(self.w.maint)
        response = self.client.get(reverse("engagements:detail", args=[self.w.engagement.pk]), **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Phạm vi bí mật")
        self.assertNotContains(response, reverse("engagements:export", args=[self.w.engagement.pk]))
        self.client.force_login(self.w.tester)
        response = self.client.get(reverse("engagements:detail", args=[self.w.engagement.pk]), **HOST)
        self.assertContains(response, "Phạm vi bí mật")

    def test_edit_by_pentester_is_403(self):
        self.client.force_login(self.w.tester)
        url = reverse("engagements:edit", args=[self.w.engagement.pk])
        self.assertEqual(self.client.get(url, **HOST).status_code, 403)
