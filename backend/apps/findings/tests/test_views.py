"""Four cases per endpoint (AGENTS.md step 4): anonymous, out of scope (404), visible but read-only (403), allowed."""

import io

from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.core.tests.factories import World, make_comment
from apps.findings.models import VulnStatus

HOST = {"HTTP_HOST": "localhost"}


class ViewTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def as_user(self, user):
        self.client.force_login(user)

    def get(self, url, **extra):
        return self.client.get(url, **HOST, **extra)

    def post(self, url, data=None, **extra):
        return self.client.post(url, data or {}, **HOST, **extra)


class DetailViewTests(ViewTestCase):
    def url(self, vuln):
        return reverse("findings:detail", args=[vuln.pk])

    def test_anonymous_redirects_to_login(self):
        response = self.get(self.url(self.w.new))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))

    def test_out_of_scope_is_404(self):
        self.as_user(self.w.dev_out)
        self.assertEqual(self.get(self.url(self.w.new)).status_code, 404)
        self.as_user(self.w.lead_out)
        self.assertEqual(self.get(self.url(self.w.new)).status_code, 404)

    def test_developer_gets_404_for_draft(self):
        self.as_user(self.w.maint)
        self.assertEqual(self.get(self.url(self.w.draft)).status_code, 404)

    def test_developer_page_hides_internal_comments_and_draft_logs(self):
        make_comment(self.w.new, self.w.tester, "Ghi chú nội bộ bí mật", internal=True)
        make_comment(self.w.new, self.w.tester, "Ghi chú công khai")
        self.as_user(self.w.viewer)
        response = self.get(self.url(self.w.new))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ghi chú công khai")
        self.assertNotContains(response, "Ghi chú nội bộ bí mật")
        logs = response.context["logs"]
        self.assertFalse(any(log.new_status == VulnStatus.DRAFT for log in logs))
        self.assertIsNone(response.context["status_form"])  # viewer cannot change status
        self.assertIsNone(response.context["assign_form"])

    def test_internal_member_sees_everything(self):
        make_comment(self.w.new, self.w.tester, "Ghi chú nội bộ bí mật", internal=True)
        self.as_user(self.w.lead)
        response = self.get(self.url(self.w.new))
        self.assertContains(response, "Ghi chú nội bộ bí mật")
        self.assertIsNotNone(response.context["assign_form"])


class StatusViewTests(ViewTestCase):
    def url(self):
        return reverse("findings:status", args=[self.w.new.pk])

    def data(self, status, **extra):
        return {"status": status, "revision": self.w.new.revision, **extra}

    def test_anonymous_fetch_gets_401(self):
        response = self.post(self.url(), self.data("in_progress"), HTTP_X_REQUESTED_WITH="fetch")
        self.assertEqual(response.status_code, 401)

    def test_out_of_scope_is_404(self):
        self.as_user(self.w.tester_out)
        self.assertEqual(self.post(self.url(), self.data("in_progress")).status_code, 404)

    def test_viewer_is_403(self):
        self.as_user(self.w.viewer)
        self.assertEqual(self.post(self.url(), self.data("in_progress")).status_code, 403)

    def test_assigned_maintainer_moves_forward(self):
        self.as_user(self.w.maint)
        response = self.post(self.url(), self.data("in_progress"))
        self.assertEqual(response.status_code, 302)
        self.w.new.refresh_from_db()
        self.assertEqual(self.w.new.status, VulnStatus.IN_PROGRESS)

    def test_stale_revision_returns_409(self):
        self.as_user(self.w.tester)
        response = self.post(self.url(), {"status": "in_progress", "revision": self.w.new.revision - 1})
        self.assertEqual(response.status_code, 409)

    def test_missing_final_comment_returns_422_and_keeps_input(self):
        self.as_user(self.w.tester)
        response = self.post(self.url(), self.data("fixed", note="ghi chú giữ lại"))
        self.assertEqual(response.status_code, 422)
        self.assertContains(response, "ghi chú giữ lại", status_code=422)


class AssignViewTests(ViewTestCase):
    def url(self):
        return reverse("findings:assign", args=[self.w.new.pk])

    def data(self, user):
        return {"assignee": str(user.pk), "due_date": "", "revision": self.w.new.revision}

    def test_anonymous_redirects(self):
        self.assertEqual(self.post(self.url(), self.data(self.w.maint)).status_code, 302)

    def test_out_of_scope_is_404(self):
        self.as_user(self.w.dev_out)
        self.assertEqual(self.post(self.url(), self.data(self.w.maint)).status_code, 404)

    def test_developer_is_403(self):
        self.as_user(self.w.maint)
        self.assertEqual(self.post(self.url(), self.data(self.w.maint)).status_code, 403)

    def test_lead_assigns(self):
        self.as_user(self.w.lead)
        self.assertEqual(self.post(self.url(), self.data(self.w.viewer)).status_code, 302)
        self.w.new.refresh_from_db()
        self.assertEqual(self.w.new.assigned_to, self.w.viewer)

    def test_outsider_developer_is_not_a_valid_choice(self):
        self.as_user(self.w.lead)
        self.assertEqual(self.post(self.url(), self.data(self.w.dev_out)).status_code, 422)


class CreateAndEditViewTests(ViewTestCase):
    def test_create_requires_login(self):
        self.assertEqual(self.get(reverse("findings:create")).status_code, 302)

    def test_create_from_out_of_scope_engagement_is_404(self):
        self.as_user(self.w.tester)
        url = reverse("engagements:vuln_create", args=[self.w.other_engagement.pk])
        self.assertEqual(self.get(url).status_code, 404)

    def test_developer_cannot_create(self):
        self.as_user(self.w.maint)
        self.assertEqual(self.get(reverse("findings:create")).status_code, 403)
        url = reverse("engagements:vuln_create", args=[self.w.engagement.pk])
        self.assertEqual(self.get(url).status_code, 403)

    def test_dialog_create_returns_201_with_location(self):
        self.as_user(self.w.tester)
        url = reverse("engagements:vuln_create", args=[self.w.engagement.pk])
        response = self.post(url, {"engagement": self.w.engagement.pk, "title": "IDOR", "severity": "high",
                                   "description": "Mô tả"}, HTTP_X_VULNTRACK_DIALOG="1")
        self.assertEqual(response.status_code, 201)
        self.assertIn("/vulnerabilities/", response.json()["location"])

    def test_dialog_validation_error_returns_422_html(self):
        self.as_user(self.w.tester)
        response = self.post(reverse("findings:create"), {"title": ""}, HTTP_X_VULNTRACK_DIALOG="1")
        self.assertEqual(response.status_code, 422)
        self.assertIn("html", response.json())

    def test_edit_four_cases(self):
        url = reverse("findings:edit", args=[self.w.new.pk])
        self.assertEqual(self.get(url).status_code, 302)
        self.as_user(self.w.dev_out)
        self.assertEqual(self.get(url).status_code, 404)
        self.as_user(self.w.maint)
        self.assertEqual(self.get(url).status_code, 403)
        self.as_user(self.w.tester)
        self.assertEqual(self.get(url).status_code, 200)

    def test_edit_with_stale_revision_is_409(self):
        self.as_user(self.w.tester)
        url = reverse("findings:edit", args=[self.w.new.pk])
        response = self.post(url, {"revision": self.w.new.revision - 1, "title": "Mới",
                                   "engagement": self.w.engagement.pk, "severity": "low", "description": "x"})
        self.assertEqual(response.status_code, 409)


class ListAndSearchTests(ViewTestCase):
    def test_developer_list_and_search_exclude_drafts(self):
        self.as_user(self.w.maint)
        response = self.get(reverse("findings:list"))
        codes = [v.vuln_code for v in response.context["page"].object_list]
        self.assertIn(self.w.new.vuln_code, codes)
        self.assertNotIn(self.w.draft.vuln_code, codes)
        response = self.get(reverse("core:search"), data={"type": "vulnerabilities", "q": self.w.draft.vuln_code})
        self.assertEqual(response.context["page"].paginator.count, 0)

    def test_developer_cannot_filter_by_draft_status(self):
        self.as_user(self.w.maint)
        response = self.get(reverse("findings:list"), data={"status": "draft"})
        self.assertEqual(response.context["vfilter"].status, "")

    def test_counts_respect_scope(self):
        self.as_user(self.w.tester)
        response = self.get(reverse("findings:list"))
        self.assertEqual(response.context["page"].paginator.count, 2)  # draft + new on PAY, not CRM


class ExportTests(ViewTestCase):
    def url(self):
        return reverse("engagements:export", args=[self.w.engagement.pk])

    def test_four_cases(self):
        self.assertEqual(self.post(self.url()).status_code, 302)
        self.as_user(self.w.lead_out)
        self.assertEqual(self.post(self.url()).status_code, 404)
        self.as_user(self.w.maint)
        self.assertEqual(self.post(self.url()).status_code, 403)
        self.as_user(self.w.tester)
        response = self.post(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment;", response["Content-Disposition"])

    def test_formulas_are_written_as_text_and_drafts_included(self):
        self.w.new.title = "=HYPERLINK(\"http://evil\",\"x\")"
        self.w.new.save(update_fields=["title"])
        self.as_user(self.w.lead)
        wb = load_workbook(io.BytesIO(self.post(self.url()).content))
        rows = list(wb.active.iter_rows(min_row=2))
        codes = [r[0].value for r in rows]
        self.assertIn(self.w.draft.vuln_code, codes)
        title_cell = next(r[1] for r in rows if r[0].value == self.w.new.vuln_code)
        self.assertEqual(title_cell.data_type, "s")
        self.assertTrue(title_cell.value.startswith("="))
