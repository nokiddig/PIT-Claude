from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from apps.applications import services
from apps.applications.models import ApplicationMember
from apps.core.exceptions import BusinessRuleError
from apps.core.tests.factories import World, make_user

HOST = {"HTTP_HOST": "localhost"}


class GrantMembershipTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def grant(self, actor, user, role):
        return services.grant_membership(actor, self.w.app.pk, email=user.email.upper(), app_role=role)

    def test_lead_adds_developers_only(self):
        self.grant(self.w.lead, self.w.dev_out, "dev_viewer")
        with self.assertRaises(PermissionDenied):
            self.grant(self.w.lead, self.w.tester_out, "pentester")
        with self.assertRaises(PermissionDenied):
            self.grant(self.w.lead, self.w.dev_out, "owner")

    def test_role_must_match_global_role(self):
        with self.assertRaises(BusinessRuleError):
            self.grant(self.w.admin, self.w.tester_out, "dev_maintainer")
        with self.assertRaises(BusinessRuleError):
            self.grant(self.w.admin, self.w.dev_out, "pentester")

    def test_one_work_role_per_application_plus_owner(self):
        with self.assertRaises(BusinessRuleError):
            self.grant(self.w.admin, self.w.maint, "dev_viewer")
        self.grant(self.w.admin, self.w.maint, "owner")
        self.assertEqual(ApplicationMember.objects.filter(user=self.w.maint, application=self.w.app).count(), 2)

    def test_unverified_account_cannot_be_added(self):
        with self.assertRaises(BusinessRuleError):
            self.grant(self.w.admin, make_user("developer", verified=False), "dev_viewer")

    def test_revoking_maintainer_drops_open_assignments(self):
        member = ApplicationMember.objects.get(user=self.w.maint, application=self.w.app)
        dropped = services.revoke_membership(self.w.admin, member.pk)
        self.assertEqual(dropped, 1)
        self.w.new.refresh_from_db()
        self.assertIsNone(self.w.new.assigned_to)


class MemberAddViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def post(self, role="dev_viewer"):
        return self.client.post(reverse("applications:member_add", args=[self.w.app.pk]),
                                {"email": self.w.dev_out.email, "app_role": role}, **HOST)

    def test_four_cases(self):
        self.assertEqual(self.post().status_code, 302)  # anonymous → login
        self.client.force_login(self.w.lead_out)
        self.assertEqual(self.post().status_code, 404)
        self.client.force_login(self.w.tester)
        self.assertEqual(self.post().status_code, 403)
        self.client.force_login(self.w.lead)
        self.assertEqual(self.post().status_code, 302)
        self.assertTrue(ApplicationMember.objects.filter(user=self.w.dev_out, application=self.w.app).exists())

    def test_developer_sees_contacts_not_full_roster(self):
        self.client.force_login(self.w.viewer)
        response = self.client.get(reverse("applications:detail", args=[self.w.app.pk]), **HOST)
        roles = {m.app_role for m in response.context["team"]}
        self.assertEqual(roles, {"dev_maintainer", "dev_viewer"})
        self.assertIsNone(response.context["member_form"])


class AdminAreaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_admin_pages_are_admin_only(self):
        urls = [reverse(n) for n in ("vtadmin:users", "vtadmin:applications", "vtadmin:engagements",
                                     "vtadmin:vulnerabilities", "vtadmin:tags", "vtadmin:audit")]
        for url in urls:
            self.client.logout()
            self.assertEqual(self.client.get(url, **HOST).status_code, 302, url)
            self.client.force_login(self.w.lead)
            self.assertEqual(self.client.get(url, **HOST).status_code, 403, url)
            self.client.force_login(self.w.admin)
            self.assertEqual(self.client.get(url, **HOST).status_code, 200, url)

    def test_archiving_application_hides_it_from_members(self):
        self.client.force_login(self.w.admin)
        url = reverse("vtadmin:app_set_status", args=[self.w.app.pk, "archived"])
        self.assertEqual(self.client.post(url, **HOST).status_code, 302)
        self.client.force_login(self.w.lead)
        response = self.client.get(reverse("applications:detail", args=[self.w.app.pk]), **HOST)
        self.assertEqual(response.status_code, 404)
