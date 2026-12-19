"""A Lead edits the details of an application they coordinate (DEC-32)."""

from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from apps.applications import services
from apps.audit.models import AuditEvent
from apps.core.tests.factories import World

HOST = {"HTTP_HOST": "localhost"}

NEW_DATA = {
    "app_code": "HACK",  # disabled on edit: must be ignored
    "name": "Cổng thanh toán mới",
    "description": "Mô tả mới",
    "owner_team": "Đội thanh toán",
    "criticality": "tier1",
}


def service_data(**changes):
    data = {k: v for k, v in NEW_DATA.items() if k != "app_code"}
    data.update(changes)
    return data


class EditViewAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def url(self, app=None):
        return reverse("applications:edit", args=[(app or self.w.app).pk])

    def assert_unchanged(self):
        self.w.app.refresh_from_db()
        self.assertEqual(self.w.app.name, "Ứng dụng PAY")
        self.assertFalse(AuditEvent.objects.filter(action="application.update").exists())

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url(), **HOST)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))

    def test_outsiders_get_404(self):
        for user in (self.w.lead_out, self.w.tester_out, self.w.dev_out):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url(), **HOST).status_code, 404, user.username)
            self.assertEqual(self.client.post(self.url(), NEW_DATA, **HOST).status_code, 404, user.username)
        self.assert_unchanged()

    def test_members_without_coordination_get_403(self):
        for user in (self.w.tester, self.w.maint, self.w.viewer):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url(), **HOST).status_code, 403, user.username)
            self.assertEqual(self.client.post(self.url(), NEW_DATA, **HOST).status_code, 403, user.username)
        self.assert_unchanged()

    def test_archived_application_is_out_of_scope_even_for_its_lead(self):
        self.w.app.status = "archived"
        self.w.app.save(update_fields=["status"])
        self.client.force_login(self.w.lead)
        self.assertEqual(self.client.get(self.url(), **HOST).status_code, 404)

    def test_lead_member_opens_the_form_with_a_locked_code(self):
        self.client.force_login(self.w.lead)
        response = self.client.get(self.url(), **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].fields["app_code"].disabled)
        self.assertContains(response, reverse("applications:detail", args=[self.w.app.pk]))

    def test_lead_member_saves_details_but_not_the_code(self):
        self.client.force_login(self.w.lead)
        response = self.client.post(self.url(), NEW_DATA, **HOST)
        self.assertRedirects(response, reverse("applications:detail", args=[self.w.app.pk]),
                             fetch_redirect_response=False)
        self.w.app.refresh_from_db()
        self.assertEqual(self.w.app.app_code, "PAY")
        self.assertEqual(
            (self.w.app.name, self.w.app.description, self.w.app.owner_team, self.w.app.criticality),
            ("Cổng thanh toán mới", "Mô tả mới", "Đội thanh toán", "tier1"),
        )
        event = AuditEvent.objects.get(action="application.update")
        self.assertEqual(event.actor, self.w.lead)
        self.assertEqual(event.details["fields"], ["criticality", "description", "name", "owner_team"])

    def test_invalid_form_keeps_input_and_saves_nothing(self):
        self.client.force_login(self.w.lead)
        response = self.client.post(self.url(), {**NEW_DATA, "name": ""}, **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["name"])
        self.assertContains(response, "Mô tả mới")
        self.assert_unchanged()

    def test_admin_may_edit_from_the_workspace_too(self):
        self.client.force_login(self.w.admin)
        self.assertEqual(self.client.post(self.url(), NEW_DATA, **HOST).status_code, 302)
        self.w.app.refresh_from_db()
        self.assertEqual(self.w.app.name, "Cổng thanh toán mới")

    def test_lead_still_cannot_archive_or_use_the_admin_area(self):
        self.client.force_login(self.w.lead)
        for url in (reverse("vtadmin:app_edit", args=[self.w.app.pk]),
                    reverse("vtadmin:app_set_status", args=[self.w.app.pk, "archived"])):
            self.assertEqual(self.client.post(url, NEW_DATA, **HOST).status_code, 403, url)
        self.w.app.refresh_from_db()
        self.assertEqual(self.w.app.status, "active")


class EditButtonTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def detail(self, user):
        self.client.force_login(user)
        return self.client.get(reverse("applications:detail", args=[self.w.app.pk]), **HOST)

    def test_coordinators_see_the_button(self):
        edit_url = reverse("applications:edit", args=[self.w.app.pk])
        for user in (self.w.lead, self.w.admin):
            self.assertContains(self.detail(user), f'href="{edit_url}"', msg_prefix=user.username)

    def test_others_do_not(self):
        edit_url = reverse("applications:edit", args=[self.w.app.pk])
        for user in (self.w.tester, self.w.maint, self.w.viewer):
            self.assertNotContains(self.detail(user), edit_url, msg_prefix=user.username)


class UpdateServiceRecheckTests(TestCase):
    """The service re-checks the right inside its transaction, whoever calls it."""

    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_refuses_users_who_may_not_edit(self):
        for user in (self.w.tester, self.w.maint, self.w.lead_out):
            with self.assertRaises(PermissionDenied, msg=user.username):
                services.update_application(user, self.w.app, service_data())
        self.assertFalse(AuditEvent.objects.filter(action="application.update").exists())

    def test_refuses_a_lead_whose_membership_is_gone(self):
        self.w.app.members.filter(user=self.w.lead).delete()
        with self.assertRaises(PermissionDenied):
            services.update_application(self.w.lead, self.w.app, service_data())

    def test_refuses_a_deactivated_admin(self):
        self.w.admin.is_active = False
        self.w.admin.save(update_fields=["is_active"])
        with self.assertRaises(PermissionDenied):
            services.update_application(self.w.admin, self.w.app, service_data())

    def test_admin_area_still_edits_archived_applications(self):
        self.w.app.status = "archived"
        self.w.app.save(update_fields=["status"])
        app = services.update_application(self.w.admin, self.w.app, service_data(name="Đã lưu trữ"))
        self.assertEqual(app.name, "Đã lưu trữ")
