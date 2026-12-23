"""Excel export of the Vulnerabilities list as currently filtered (DEC-34, review D-12)."""

import io

from django.urls import reverse
from openpyxl import load_workbook

from apps.audit.models import AuditEvent
from apps.core.tests.factories import make_vuln
from apps.findings import exports
from apps.findings.models import VulnStatus

from .test_views import ViewTestCase

CODE = 1


class ListExportTests(ViewTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        w = cls.w
        cls.critical = make_vuln(w.engagement, w.tester, status=VulnStatus.FIXED, severity="critical")
        cls.low = make_vuln(w.engagement, w.tester, status=VulnStatus.IN_PROGRESS, severity="low")
        cls.other_draft = make_vuln(w.other_engagement, w.admin, status=VulnStatus.DRAFT)

    def url(self, query=""):
        return reverse("findings:export") + query

    def export(self, user, query=""):
        self.as_user(user)
        response = self.post(self.url(query))
        self.assertEqual(response.status_code, 200)
        return response

    def codes(self, response):
        sheet = load_workbook(io.BytesIO(response.content)).active
        return [row[CODE].value for row in sheet.iter_rows(min_row=2)]

    def test_four_cases(self):
        response = self.post(self.url())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))
        for user in (self.w.maint, self.w.viewer, self.w.dev_out):
            self.as_user(user)
            self.assertEqual(self.post(self.url()).status_code, 403, user.username)
        response = self.export(self.w.tester)
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertIn(".xlsx", response["Content-Disposition"])

    def test_get_is_refused(self):
        self.as_user(self.w.lead)
        self.assertEqual(self.get(self.url()).status_code, 405)

    def test_only_published_reports_the_user_can_see(self):
        codes = self.codes(self.export(self.w.lead))
        self.assertCountEqual(codes, [self.w.new.vuln_code, self.critical.vuln_code, self.low.vuln_code])
        codes = self.codes(self.export(self.w.admin))
        self.assertIn(self.w.other.vuln_code, codes)
        self.assertNotIn(self.w.draft.vuln_code, codes)
        self.assertNotIn(self.other_draft.vuln_code, codes)
        self.assertEqual(self.codes(self.export(self.w.lead_out)), [])

    def test_follows_the_current_filter(self):
        self.assertEqual(self.codes(self.export(self.w.lead, "?severity=critical")), [self.critical.vuln_code])
        self.assertEqual(self.codes(self.export(self.w.lead, "?status=draft")), [])
        # A filter naming an application outside the user's scope yields nothing, never its reports.
        self.assertEqual(self.codes(self.export(self.w.lead, f"?application={self.w.other_app.pk}")), [])
        self.assertEqual(self.codes(self.export(self.w.lead, "?assignee=none&sort=code")),
                         sorted([self.critical.vuln_code, self.low.vuln_code]))

    def test_rows_follow_the_selected_sort(self):
        codes = self.codes(self.export(self.w.lead, "?sort=severity"))
        self.assertEqual(codes[0], self.critical.vuln_code)
        self.assertEqual(codes[-1], self.low.vuln_code)
        codes = self.codes(self.export(self.w.lead, "?sort=code"))
        self.assertEqual(codes, sorted(codes))

    def test_same_nine_columns_as_the_engagement_export(self):
        sheet = load_workbook(io.BytesIO(self.export(self.w.lead).content)).active
        header = [cell.value for cell in next(sheet.iter_rows(max_row=1))]
        self.assertEqual(header, [title for title, _ in exports.COLUMNS])

    def test_records_an_audit_event_with_filter_and_row_count(self):
        self.export(self.w.tester, "?severity=low&q=")
        event = AuditEvent.objects.get(action="vulnerability.export")
        self.assertEqual(event.actor, self.w.tester)
        self.assertEqual(event.details, {"severity": "low", "sort": "updated", "rows": 1})
        self.assertEqual(event.object_label, "Danh sách Vulnerability")

    def test_button_only_for_internal_roles_and_keeps_the_filter(self):
        self.as_user(self.w.lead)
        page = self.get(reverse("findings:list") + "?severity=high&page=2")
        self.assertContains(page, 'action="/vulnerabilities/export/?severity=high&amp;sort=updated"')
        page = self.get(reverse("findings:list") + "?status=draft")
        self.assertNotContains(page, "/vulnerabilities/export/")
        self.as_user(self.w.maint)
        self.assertNotContains(self.get(reverse("findings:list")), "/vulnerabilities/export/")
