"""Permission matrix (access-control.md, DEC-01/DEC-02, review B-01..B-04)."""

from django.test import TestCase

from apps.applications.models import ApplicationMember
from apps.core.permissions import (
    AppAccess,
    assignment_candidates,
    can_export_vulnerability_list,
    can_view_profile,
    creatable_engagements,
    exportable_vulnerabilities,
    manageable_applications,
    visible_applications,
    visible_engagements,
    visible_vulnerabilities,
)
from apps.findings.models import VulnStatus

from .factories import World, add_member, make_user


class VisibilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_admin_sees_every_active_application(self):
        self.assertEqual(set(visible_applications(self.w.admin)), {self.w.app, self.w.other_app})

    def test_member_sees_only_own_applications(self):
        for user in (self.w.lead, self.w.tester, self.w.maint, self.w.viewer):
            self.assertEqual(list(visible_applications(user)), [self.w.app], user.username)

    def test_users_without_membership_see_nothing(self):
        for user in (self.w.lead_out, self.w.tester_out, self.w.dev_out):
            self.assertFalse(visible_applications(user).exists(), user.username)
            self.assertFalse(visible_vulnerabilities(user).exists(), user.username)

    def test_inactive_member_sees_nothing(self):
        self.w.maint.is_active = False
        self.w.maint.save(update_fields=["is_active"])
        self.assertFalse(visible_vulnerabilities(self.w.maint).exists())

    def test_developer_never_sees_drafts(self):
        for user in (self.w.maint, self.w.viewer):
            self.assertNotIn(self.w.draft, visible_vulnerabilities(user))
            self.assertIn(self.w.new, visible_vulnerabilities(user))

    def test_internal_members_see_drafts(self):
        for user in (self.w.lead, self.w.tester, self.w.admin):
            self.assertIn(self.w.draft, visible_vulnerabilities(user))

    def test_list_export_is_internal_and_never_holds_drafts_dec34(self):
        for user in (self.w.admin, self.w.lead, self.w.tester):
            self.assertTrue(can_export_vulnerability_list(user), user.username)
            rows = exportable_vulnerabilities(user)
            self.assertFalse(rows.filter(status=VulnStatus.DRAFT).exists(), user.username)
            self.assertLessEqual(set(rows), set(visible_vulnerabilities(user)), user.username)
        self.assertIn(self.w.new, exportable_vulnerabilities(self.w.lead))
        self.assertNotIn(self.w.other, exportable_vulnerabilities(self.w.lead))
        for user in (self.w.maint, self.w.viewer, self.w.dev_out):
            self.assertFalse(can_export_vulnerability_list(user), user.username)
            self.assertFalse(exportable_vulnerabilities(user).exists(), user.username)
        self.w.lead.is_active = False
        self.assertFalse(can_export_vulnerability_list(self.w.lead))

    def test_archived_application_hides_its_tree_even_for_admin(self):
        self.w.app.status = "archived"
        self.w.app.save(update_fields=["status"])
        self.assertNotIn(self.w.app, visible_applications(self.w.admin))
        self.assertFalse(visible_engagements(self.w.admin).filter(application=self.w.app).exists())
        self.assertFalse(visible_vulnerabilities(self.w.admin).filter(application=self.w.app).exists())

    def test_archived_engagement_hidden_but_reports_stay_visible(self):
        self.w.engagement.status = "archived"
        self.w.engagement.save(update_fields=["status"])
        self.assertNotIn(self.w.engagement, visible_engagements(self.w.lead))
        self.assertIn(self.w.new, visible_vulnerabilities(self.w.lead))


class AppAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def access(self, user):
        return AppAccess(user, self.w.app)

    def test_coordinators(self):
        for user in (self.w.admin, self.w.lead):
            a = self.access(user)
            self.assertTrue(a.is_coordinator and a.can_manage_engagements and a.can_add_developer, user.username)
            self.assertTrue(a.can_export and a.can_create_vulnerability)
        self.assertTrue(self.access(self.w.admin).can_add_owner)
        self.assertFalse(self.access(self.w.lead).can_add_owner)

    def test_coordinators_edit_application_details_dec32(self):
        for user in (self.w.admin, self.w.lead):
            self.assertTrue(self.access(user).can_edit_application, user.username)
        for user in (self.w.lead_out, self.w.tester, self.w.tester_out, self.w.maint, self.w.viewer, self.w.dev_out):
            self.assertFalse(self.access(user).can_edit_application, user.username)
        self.w.app.status = "archived"
        self.assertFalse(AppAccess(self.w.lead, self.w.app).can_edit_application)

    def test_coordinators_manage_developer_rows_only_dec33(self):
        rows = {m.user_id: m for m in ApplicationMember.objects.filter(application=self.w.app)}
        dev_rows = [rows[self.w.maint.pk], rows[self.w.viewer.pk]]
        for user in (self.w.admin, self.w.lead):
            for row in dev_rows:
                self.assertTrue(self.access(user).can_manage_developer(row), user.username)
            self.assertFalse(self.access(user).can_manage_developer(rows[self.w.tester.pk]), user.username)
        for user in (self.w.lead_out, self.w.tester, self.w.maint, self.w.viewer, self.w.dev_out):
            self.assertFalse(self.access(user).can_manage_developer(dev_rows[1]), user.username)
        self.w.app.status = "archived"
        self.assertFalse(AppAccess(self.w.lead, self.w.app).can_manage_developer(dev_rows[1]))

    def test_lead_without_membership_has_no_access(self):
        a = self.access(self.w.lead_out)
        self.assertFalse(a.can_view)
        self.assertFalse(a.is_coordinator)
        self.assertFalse(a.can_export)

    def test_pentester_processes_but_does_not_coordinate(self):
        a = self.access(self.w.tester)
        self.assertTrue(a.can_process and a.can_create_vulnerability and a.can_export)
        self.assertFalse(a.can_manage_engagements)
        self.assertFalse(a.can_add_developer)

    def test_pentester_cannot_edit_closed_report_but_lead_can(self):
        self.w.new.status = VulnStatus.FIXED
        self.assertFalse(self.access(self.w.tester).can_edit_vuln(self.w.new))
        self.assertTrue(self.access(self.w.lead).can_edit_vuln(self.w.new))

    def test_developers_get_no_internal_capability(self):
        for user in (self.w.maint, self.w.viewer):
            a = self.access(user)
            self.assertTrue(a.can_view)
            self.assertFalse(a.is_internal or a.can_export or a.can_write_internal_comment, user.username)
            self.assertFalse(a.can_edit_vuln(self.w.new))
            self.assertFalse(a.can_assign(self.w.new))
            self.assertFalse(a.can_upload(self.w.new))
            self.assertFalse(a.can_view_vuln(self.w.draft))

    def test_assigned_maintainer_transitions_only(self):
        a = self.access(self.w.maint)
        self.assertEqual(a.status_targets(self.w.new), [VulnStatus.IN_PROGRESS])
        self.w.new.status = VulnStatus.IN_PROGRESS
        self.assertEqual(a.status_targets(self.w.new), [VulnStatus.IN_REVIEW])
        self.w.new.status = VulnStatus.IN_REVIEW
        self.assertEqual(a.status_targets(self.w.new), [])

    def test_maintainer_not_assigned_and_viewer_cannot_change_status(self):
        self.w.new.assigned_to = None
        self.assertEqual(self.access(self.w.maint).status_targets(self.w.new), [])
        self.w.new.assigned_to = self.w.viewer
        self.assertEqual(self.access(self.w.viewer).status_targets(self.w.new), [])

    def test_processing_group_may_move_to_any_other_status(self):
        targets = self.access(self.w.tester).status_targets(self.w.new)
        self.assertNotIn(VulnStatus.NEW, targets)
        self.assertEqual(len(targets), len(VulnStatus.values) - 1)

    def test_attachment_delete_is_own_upload_unless_coordinator(self):
        class Upload:
            uploaded_by_id = None

        upload = Upload()
        upload.uploaded_by_id = self.w.lead.pk
        self.assertFalse(self.access(self.w.tester).can_delete_attachment(self.w.new, upload))
        self.assertTrue(self.access(self.w.lead).can_delete_attachment(self.w.new, upload))
        upload.uploaded_by_id = self.w.tester.pk
        self.assertTrue(self.access(self.w.tester).can_delete_attachment(self.w.new, upload))


class ScopedHelperTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_creatable_engagements(self):
        self.assertIn(self.w.engagement, creatable_engagements(self.w.tester))
        self.assertNotIn(self.w.other_engagement, creatable_engagements(self.w.tester))
        self.assertFalse(creatable_engagements(self.w.maint).exists())
        self.assertFalse(creatable_engagements(self.w.tester_out).exists())

    def test_manageable_applications(self):
        self.assertEqual(list(manageable_applications(self.w.lead)), [self.w.app])
        self.assertFalse(manageable_applications(self.w.tester).exists())
        self.assertFalse(manageable_applications(self.w.lead_out).exists())

    def test_assignment_candidates_follow_dec02(self):
        outsider_dev = self.w.dev_out
        lead_candidates = set(assignment_candidates(AppAccess(self.w.lead, self.w.app)))
        self.assertEqual(lead_candidates, {self.w.maint, self.w.viewer})
        tester_candidates = set(assignment_candidates(AppAccess(self.w.tester, self.w.app)))
        self.assertEqual(tester_candidates, {self.w.maint})
        self.assertNotIn(outsider_dev, lead_candidates)
        self.assertFalse(assignment_candidates(AppAccess(self.w.maint, self.w.app)).exists())

    def test_assignment_candidates_skip_inactive_and_unverified(self):
        self.w.maint.is_active = False
        self.w.maint.save(update_fields=["is_active"])
        unverified = make_user("developer", verified=False)
        add_member(self.w.app, unverified, "dev_maintainer")
        candidates = set(assignment_candidates(AppAccess(self.w.lead, self.w.app)))
        self.assertEqual(candidates, {self.w.viewer})

    def test_profile_visibility_b04(self):
        self.assertTrue(can_view_profile(self.w.maint, self.w.maint))
        self.assertTrue(can_view_profile(self.w.maint, self.w.tester))  # share PAY
        self.assertFalse(can_view_profile(self.w.maint, self.w.dev_out))
        self.assertTrue(can_view_profile(self.w.admin, self.w.dev_out))
        self.w.app.status = "archived"
        self.w.app.save(update_fields=["status"])
        self.assertFalse(can_view_profile(self.w.maint, self.w.tester))

    def test_membership_rows_are_the_source_of_access(self):
        ApplicationMember.objects.filter(user=self.w.tester).delete()
        self.assertFalse(AppAccess(self.w.tester, self.w.app).can_view)
