from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from apps.applications import services
from apps.applications.models import ApplicationMember
from apps.audit.models import AuditEvent
from apps.core.exceptions import BusinessRuleError
from apps.core.tests.factories import World, add_member, make_user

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


class LeadManagesDevelopersTests(TestCase):
    """Review A-08, DEC-33: a coordinating Lead changes Maintainer ↔ Viewer and revokes developers."""

    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def member(self, user):
        return ApplicationMember.objects.get(user=user, application=self.w.app)

    def test_permission(self):
        from apps.core.permissions import AppAccess

        dev_rows = [self.member(self.w.maint), self.member(self.w.viewer)]
        other_rows = [self.member(self.w.tester), self.member(self.w.lead)]
        for user in (self.w.lead, self.w.admin):
            access = AppAccess(user, self.w.app)
            self.assertTrue(all(access.can_manage_developer(m) for m in dev_rows), user.username)
            self.assertFalse(any(access.can_manage_developer(m) for m in other_rows), user.username)
        for user in (self.w.lead_out, self.w.tester, self.w.maint, self.w.viewer):
            access = AppAccess(user, self.w.app)
            self.assertFalse(any(access.can_manage_developer(m) for m in dev_rows), user.username)

    def test_lead_switches_viewer_and_maintainer(self):
        services.change_membership(self.w.lead, self.member(self.w.viewer).pk, "dev_maintainer")
        self.assertEqual(self.member(self.w.viewer).app_role, "dev_maintainer")
        _, dropped = services.change_membership(self.w.lead, self.member(self.w.maint).pk, "dev_viewer")
        self.assertEqual(dropped, 1)  # a viewer cannot keep an assignment
        self.w.new.refresh_from_db()
        self.assertIsNone(self.w.new.assigned_to)
        event = AuditEvent.objects.filter(action="membership.change").latest("created_at")
        self.assertEqual(event.actor, self.w.lead)

    def test_lead_revokes_a_developer(self):
        dropped = services.revoke_membership(self.w.lead, self.member(self.w.maint).pk)
        self.assertEqual(dropped, 1)
        self.assertFalse(ApplicationMember.objects.filter(user=self.w.maint, application=self.w.app).exists())
        self.assertEqual(AuditEvent.objects.get(action="membership.revoke").actor, self.w.lead)

    def test_lead_cannot_touch_other_roles_or_promote_out_of_developer_roles(self):
        with self.assertRaises(PermissionDenied):
            services.revoke_membership(self.w.lead, self.member(self.w.tester).pk)
        with self.assertRaises(PermissionDenied):
            services.change_membership(self.w.lead, self.member(self.w.tester).pk, "dev_viewer")
        owner = add_member(self.w.app, self.w.maint, "owner")
        with self.assertRaises(PermissionDenied):
            services.revoke_membership(self.w.lead, owner.pk)
        self.assertTrue(ApplicationMember.objects.filter(pk=self.member(self.w.tester).pk).exists())

    def test_others_are_refused_inside_the_transaction(self):
        row = self.member(self.w.viewer).pk
        for user in (self.w.lead_out, self.w.tester, self.w.maint):
            with self.assertRaises(PermissionDenied, msg=user.username):
                services.revoke_membership(user, row)
        self.member(self.w.lead).delete()  # the lead lost the application meanwhile
        with self.assertRaises(PermissionDenied):
            services.change_membership(self.w.lead, row, "dev_maintainer")
        self.assertEqual(self.member(self.w.viewer).app_role, "dev_viewer")

    def test_admin_area_rules_are_unchanged(self):
        services.revoke_membership(self.w.admin, self.member(self.w.tester).pk)
        self.assertFalse(ApplicationMember.objects.filter(user=self.w.tester, application=self.w.app).exists())


class LeadManagesDevelopersViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def url(self, name, user, app=None):
        app = app or self.w.app
        row = ApplicationMember.objects.get(user=user, application=app)
        return reverse(f"applications:{name}", args=[app.pk, row.pk])

    def test_four_cases_for_change_and_revoke(self):
        change = self.url("member_change", self.w.viewer)
        revoke = self.url("member_revoke", self.w.viewer)
        for url, data in ((change, {"app_role": "dev_maintainer"}), (revoke, {})):
            self.client.logout()
            response = self.client.post(url, data, **HOST)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response["Location"].startswith("/login/"))
            for user, code in ((self.w.lead_out, 404), (self.w.dev_out, 404), (self.w.tester, 403),
                               (self.w.maint, 403)):
                self.client.force_login(user)
                self.assertEqual(self.client.post(url, data, **HOST).status_code, code, f"{url} {user.username}")
        self.assertEqual(ApplicationMember.objects.get(user=self.w.viewer, application=self.w.app).app_role,
                         "dev_viewer")
        self.client.force_login(self.w.lead)
        self.assertEqual(self.client.post(change, {"app_role": "dev_maintainer"}, **HOST).status_code, 302)
        self.assertEqual(ApplicationMember.objects.get(user=self.w.viewer, application=self.w.app).app_role,
                         "dev_maintainer")
        self.assertEqual(self.client.post(revoke, **HOST).status_code, 302)
        self.assertFalse(ApplicationMember.objects.filter(user=self.w.viewer, application=self.w.app).exists())

    def test_lead_gets_403_on_non_developer_rows_and_404_on_other_applications(self):
        self.client.force_login(self.w.lead)
        self.assertEqual(self.client.post(self.url("member_revoke", self.w.tester), **HOST).status_code, 403)
        other_dev = make_user("developer")
        add_member(self.w.other_app, other_dev, "dev_viewer")
        row = ApplicationMember.objects.get(user=other_dev).pk
        wrong_app = reverse("applications:member_revoke", args=[self.w.app.pk, row])
        self.assertEqual(self.client.post(wrong_app, **HOST).status_code, 404)
        self.assertTrue(ApplicationMember.objects.filter(pk=row).exists())

    def test_lead_cannot_pick_a_role_outside_developer_roles(self):
        self.client.force_login(self.w.lead)
        self.client.post(self.url("member_change", self.w.viewer), {"app_role": "pentester"}, **HOST)
        self.assertEqual(ApplicationMember.objects.get(user=self.w.viewer, application=self.w.app).app_role,
                         "dev_viewer")

    def test_detail_page_shows_actions_on_developer_rows_only(self):
        self.client.force_login(self.w.lead)
        page = self.client.get(reverse("applications:detail", args=[self.w.app.pk]), **HOST)
        self.assertContains(page, self.url("member_revoke", self.w.viewer))
        self.assertContains(page, self.url("member_change", self.w.maint))
        self.assertNotContains(page, self.url("member_revoke", self.w.tester))
        self.client.force_login(self.w.tester)
        page = self.client.get(reverse("applications:detail", args=[self.w.app.pk]), **HOST)
        self.assertNotContains(page, self.url("member_revoke", self.w.viewer))
