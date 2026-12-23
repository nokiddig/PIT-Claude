"""Four cases per endpoint (AGENTS.md step 4): anonymous, out of scope (404), visible but read-only (403), allowed."""

import io
import re
from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.attachments.models import Attachment
from apps.core.tests.factories import World, make_comment, make_vuln
from apps.findings import exports, services
from apps.findings.models import Tag, Vulnerability, VulnStatus, VulnStatusLog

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


class DetailLayoutTests(ViewTestCase):
    """Header without creation/update stamps; status history sits above the status form (DEC-29)."""

    def url(self, vuln):
        return reverse("findings:detail", args=[vuln.pk])

    def test_header_meta_drops_created_and_updated(self):
        self.as_user(self.w.lead)
        html = self.get(self.url(self.w.new)).content.decode()
        meta = re.search(r'<div class="vhead__meta">(.*?)</div>', html, re.S).group(1)
        self.assertIn("Người xử lý", meta)
        self.assertNotIn("Cập nhật", meta)
        self.assertNotIn("bởi", meta)
        self.assertNotIn(self.w.tester.full_name, meta)  # the reporter still shows under "Liên hệ"
        self.assertIn(self.w.tester.full_name, html)

    def meta_and_aside(self, user):
        self.as_user(user)
        html = self.get(self.url(self.w.new)).content.decode()
        meta = re.search(r'<div class="vhead__meta">(.*?)</div>', html, re.S).group(1)
        aside = re.search(r'<aside class="stack">(.*?)</aside>', html, re.S).group(1)
        return meta, aside

    def test_header_meta_shows_due_date_without_time(self):
        due = services.due_date_from(timezone.localdate() + timezone.timedelta(days=10))
        Vulnerability.objects.filter(pk=self.w.new.pk).update(due_date=due)
        meta, _ = self.meta_and_aside(self.w.lead)
        self.assertIn(f"Hạn: {timezone.localtime(due):%d/%m/%Y}", meta)
        self.assertNotIn("23:59", meta)

    def test_header_meta_holds_engagement_and_tags(self):
        self.w.new.tags.add(Tag.objects.create(name="Xác thực", color_hex="#2b45c4"))
        meta, aside = self.meta_and_aside(self.w.lead)
        self.assertIn(reverse("engagements:detail", args=[self.w.engagement.pk]), meta)
        self.assertIn(self.w.engagement.name, meta)
        self.assertIn("Xác thực", meta)
        self.assertNotIn(self.w.engagement.name, aside)
        self.assertNotIn("Tags</h2>", aside)

    def test_developer_meta_shows_tags_but_not_engagement_panel_info(self):
        # Unchanged visibility: the side panel that held the engagement link was internal-only.
        self.w.new.tags.add(Tag.objects.create(name="Thanh toán", color_hex="#17734a"))
        meta, _ = self.meta_and_aside(self.w.viewer)
        self.assertIn("Thanh toán", meta)
        self.assertNotIn("Engagement:", meta)

    def test_untagged_report_says_so(self):
        meta, _ = self.meta_and_aside(self.w.lead)
        self.assertIn("Tags: chưa gắn", " ".join(meta.split()))

    def test_history_is_in_the_side_column_above_the_status_form(self):
        self.as_user(self.w.tester)
        html = self.get(self.url(self.w.new)).content.decode()
        aside = html.index('<aside class="stack">')  # the page's side column, not the navigation sidebar
        history, status = html.index('id="history"'), html.index('id="status"')
        self.assertLess(aside, history)
        self.assertLess(history, status)

    def test_long_history_collapses_older_entries(self):
        for i in range(6):
            VulnStatusLog.objects.create(vulnerability=self.w.new, changed_by=self.w.tester,
                                         old_status=VulnStatus.NEW, new_status=VulnStatus.IN_PROGRESS,
                                         note=f"Lượt {i}")
        self.as_user(self.w.lead)
        response = self.get(self.url(self.w.new))
        self.assertEqual(len(response.context["recent_logs"]), 5)
        self.assertEqual(len(response.context["older_logs"]), 3)  # draft, publish, first loop entry
        self.assertContains(response, "Xem 3 thay đổi trước")
        self.assertContains(response, "Lượt 5")

    def test_template_comments_do_not_leak_into_the_page(self):
        # Django's {# #} is single-line only; a multi-line one renders as text under every form field.
        self.as_user(self.w.lead)
        self.assertNotContains(self.get(self.url(self.w.new)), "{#")

    def test_short_history_is_not_collapsed(self):
        self.as_user(self.w.lead)
        response = self.get(self.url(self.w.new))
        self.assertEqual(response.context["older_logs"], [])
        self.assertNotContains(response, "thay đổi trước")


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

    def test_closing_without_note_returns_422_and_keeps_choice(self):
        self.as_user(self.w.tester)
        response = self.post(self.url(), self.data("wont_fix", note="   "))
        self.assertEqual(response.status_code, 422)
        form = response.context["status_form"]
        self.assertTrue(form.has_error("note"))
        self.assertEqual(form["status"].value(), "wont_fix")
        self.w.new.refresh_from_db()
        self.assertEqual(self.w.new.status, VulnStatus.NEW)

    def test_closing_note_becomes_final_comment(self):
        self.as_user(self.w.tester)
        response = self.post(self.url(), self.data("fixed", note="Retest đạt, đã vá ở bản 2.3"))
        self.assertEqual(response.status_code, 302)
        self.w.new.refresh_from_db()
        self.assertEqual(self.w.new.status, VulnStatus.FIXED)
        self.assertEqual(self.w.new.final_comment, "Retest đạt, đã vá ở bản 2.3")
        self.assertEqual(self.w.new.status_logs.last().note, "Retest đạt, đã vá ở bản 2.3")

    def test_status_form_has_no_separate_final_comment_field(self):
        self.as_user(self.w.tester)
        response = self.get(reverse("findings:detail", args=[self.w.new.pk]))
        self.assertNotIn("final_comment", response.context["status_form"].fields)
        self.assertNotContains(response, 'name="final_comment"')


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


# Column positions in the exported sheet (STT, ID, TÊN LỖ HỔNG, MÔ TẢ, MỨC ĐỘ ẢNH HƯỞNG,
# TÀI NGUYÊN BỊ ẢNH HƯỞNG, MINH CHỨNG, MỨC ĐỘ NGHIÊM TRỌNG, YÊU CẦU XỬ LÝ).
NO, CODE, TITLE, DESCRIPTION, IMPACT, ASSETS, POC, SEVERITY, RECOMMENDATION = range(9)


class ExportLayoutTests(ViewTestCase):
    """Report layout: Times New Roman 12, upper-case pink header, bordered table, plain text, severity colours."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        w = cls.w
        cls.fixed_low = make_vuln(w.engagement, w.tester, status=VulnStatus.FIXED, severity="low")
        cls.critical = make_vuln(
            w.engagement, w.tester, status=VulnStatus.IN_PROGRESS, severity="critical",
            title="SQL injection ở bộ lọc giao dịch",
            description="Tham số `q` không được **lọc**.",
            technical_details="Truy vấn ghép chuỗi:\n\n```sql\nSELECT 1\n```",
            impact="Lộ *toàn bộ* dữ liệu giao dịch.",
            affected_assets=["https://pay.example.com/search", "10.0.0.5"],
            poc="1. Mở trang tìm kiếm\n2. Nhập `' OR 1=1--`",
            recommendation="Dùng **truy vấn tham số hóa**.",
        )
        cls.info = make_vuln(w.engagement, w.tester, status=VulnStatus.NEW, severity="info")
        cls.wont_fix_medium = make_vuln(w.engagement, w.tester, status=VulnStatus.WONT_FIX, severity="medium")

    def sheet(self):
        self.as_user(self.w.lead)
        response = self.post(reverse("engagements:export", args=[self.w.engagement.pk]))
        self.assertEqual(response.status_code, 200)
        return load_workbook(io.BytesIO(response.content)).active

    def row_of(self, vuln):
        return next(r for r in self.sheet().iter_rows(min_row=2) if r[CODE].value == vuln.vuln_code)

    def test_header_is_upper_case_on_light_pink(self):
        header = next(self.sheet().iter_rows(max_row=1))
        self.assertEqual([c.value for c in header], [
            "STT", "ID", "TÊN LỖ HỔNG", "MÔ TẢ", "MỨC ĐỘ ẢNH HƯỞNG", "TÀI NGUYÊN BỊ ẢNH HƯỞNG",
            "MINH CHỨNG", "MỨC ĐỘ NGHIÊM TRỌNG", "YÊU CẦU XỬ LÝ",
        ])
        for cell in header:
            self.assertEqual(cell.value, cell.value.upper())
            self.assertEqual(cell.fill.fgColor.rgb, "FF" + exports.HEADER_FILL)
            self.assertTrue(cell.font.bold)

    def test_every_table_cell_is_times_new_roman_12_with_borders(self):
        rows = list(self.sheet().iter_rows())
        self.assertEqual(len(rows), 6)  # header + 5 published reports
        for row in rows:
            self.assertEqual(len(row), 9)
            for cell in row:
                self.assertEqual((cell.font.name, cell.font.sz), ("Times New Roman", 12), cell.coordinate)
                for side in (cell.border.left, cell.border.right, cell.border.top, cell.border.bottom):
                    self.assertEqual(side.style, "thin", cell.coordinate)

    def test_drafts_and_other_engagements_excluded_sorted_by_severity(self):
        rows = list(self.sheet().iter_rows(min_row=2, values_only=True))
        self.assertEqual([r[CODE] for r in rows], [
            self.critical.vuln_code, self.w.new.vuln_code, self.wont_fix_medium.vuln_code,
            self.fixed_low.vuln_code, self.info.vuln_code,
        ])
        self.assertEqual([r[NO] for r in rows], [1, 2, 3, 4, 5])
        self.assertNotIn(self.w.draft.vuln_code, [r[CODE] for r in rows])

    def test_content_columns_are_plain_text(self):
        values = [c.value for c in self.row_of(self.critical)]
        self.assertEqual(values[TITLE], "SQL injection ở bộ lọc giao dịch")
        self.assertEqual(values[DESCRIPTION],
                         "Tham số q không được lọc.\n\nChi tiết kỹ thuật:\nTruy vấn ghép chuỗi:\n\nSELECT 1")
        self.assertEqual(values[IMPACT], "Lộ toàn bộ dữ liệu giao dịch.")
        self.assertEqual(values[ASSETS], "https://pay.example.com/search\n10.0.0.5")
        self.assertEqual(values[POC], "1. Mở trang tìm kiếm\n2. Nhập ' OR 1=1--")
        self.assertEqual(values[SEVERITY], "Critical")
        self.assertEqual(values[RECOMMENDATION], "Dùng truy vấn tham số hóa.")

    def test_severity_cells_are_coloured_per_level(self):
        fills = {r[CODE].value: r[SEVERITY].fill.fgColor.rgb for r in self.sheet().iter_rows(min_row=2)}
        expected = {
            self.critical.vuln_code: "critical", self.w.new.vuln_code: "high",
            self.wont_fix_medium.vuln_code: "medium", self.fixed_low.vuln_code: "low", self.info.vuln_code: "info",
        }
        for code, severity in expected.items():
            self.assertEqual(fills[code], "FF" + exports.SEVERITY_STYLES[severity][0], severity)
        self.assertEqual(len(set(fills.values())), 5)

    def test_rows_grow_with_their_content(self):
        sheet = self.sheet()
        height = {r[CODE].value: sheet.row_dimensions[r[CODE].row].height for r in sheet.iter_rows(min_row=2)}
        self.assertEqual(height[self.fixed_low.vuln_code], exports.LINE_HEIGHT)  # every cell fits on one line
        # The description is the tallest cell: 6 lines (text, blank, label, text, blank, code).
        self.assertEqual(height[self.critical.vuln_code], 6 * exports.LINE_HEIGHT)
        self.assertGreater(sheet.row_dimensions[1].height, exports.LINE_HEIGHT)  # MỨC ĐỘ NGHIÊM TRỌNG wraps

    def test_long_text_raises_the_row_up_to_the_excel_limit(self):
        self.critical.poc = "Gửi request tới máy chủ thanh toán. " * 40
        self.critical.save(update_fields=["poc"])
        row = self.row_of(self.critical)
        height = row[0].parent.row_dimensions[row[0].row].height
        self.assertGreater(height, 6 * exports.LINE_HEIGHT)
        self.critical.poc = "dòng\n" * 500
        self.critical.save(update_fields=["poc"])
        row = self.row_of(self.critical)
        self.assertEqual(row[0].parent.row_dimensions[row[0].row].height, exports.MAX_ROW_HEIGHT)

    def test_formulas_are_written_as_text(self):
        self.w.new.title = "=HYPERLINK(\"http://evil\",\"x\")"
        self.w.new.recommendation = "=1+1"
        self.w.new.save(update_fields=["title", "recommendation"])
        row = self.row_of(self.w.new)
        for cell in (row[TITLE], row[RECOMMENDATION]):
            self.assertEqual(cell.data_type, "s")
            self.assertTrue(cell.value.startswith("="))


    def test_control_characters_do_not_break_the_export(self):
        self.critical.poc = "```\n\x1b[31mERROR\x1b[0m\x07 stack\n```"
        self.critical.save(update_fields=["poc"])
        self.assertEqual(self.row_of(self.critical)[POC].value, "[31mERROR[0m stack")

    def test_text_longer_than_an_excel_cell_is_cut(self):
        self.critical.poc = "A" * 40_000
        self.critical.save(update_fields=["poc"])
        cell = self.row_of(self.critical)[POC]
        self.assertLessEqual(len(cell.value), 32_767)
        self.assertTrue(cell.value.endswith(exports.TRUNCATED))


def attach(vuln, name, *, section="poc", inline=False, deleted=False):
    # Metadata only: the export never opens the stored file.
    return Attachment.objects.create(
        vulnerability=vuln, uploaded_by=vuln.created_by, file_name=name, file=f"test/{name}",
        mime_type="image/png", size=10, sha256="0" * 64, section=section, is_inline=inline,
        deleted_at=timezone.now() if deleted else None,
    )


@override_settings(SITE_URL="https://vulntrack.example")
class ExportEvidenceLinkTests(ViewTestCase):
    """The MINH CHỨNG column links every file of the report's evidence section."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        w = cls.w
        cls.vuln = make_vuln(w.engagement, w.tester, poc="Gửi `' OR 1=1--` vào ô tìm kiếm.")
        cls.poc_file = attach(cls.vuln, "poc-login.png")
        cls.retest_file = attach(cls.vuln, "retest.pdf", section="retest_evidence")
        cls.general_file = attach(cls.vuln, "burp.zip", section="general")
        attach(cls.vuln, "da-go.png", deleted=True)
        attach(cls.vuln, "anh-trong-noi-dung.png", inline=True)

    def cell(self, vuln):
        self.as_user(self.w.lead)
        response = self.post(reverse("engagements:export", args=[self.w.engagement.pk]))
        sheet = load_workbook(io.BytesIO(response.content)).active
        return next(r for r in sheet.iter_rows(min_row=2) if r[CODE].value == vuln.vuln_code)[POC].value

    def link(self, attachment):
        return f"https://vulntrack.example/attachments/{attachment.pk}/content"

    def test_poc_text_then_one_link_per_evidence_file(self):
        self.assertEqual(self.cell(self.vuln), "\n".join([
            "Gửi ' OR 1=1-- vào ô tìm kiếm.",
            "",
            "Tệp minh chứng:",
            f"• poc-login.png (PoC): {self.link(self.poc_file)}",
            f"• retest.pdf (Bằng chứng retest): {self.link(self.retest_file)}",
            f"• burp.zip (Tệp chung): {self.link(self.general_file)}",
        ]))

    def test_removed_files_and_inline_images_are_not_listed(self):
        value = self.cell(self.vuln)
        self.assertNotIn("da-go.png", value)
        self.assertNotIn("anh-trong-noi-dung.png", value)

    def test_report_without_files_keeps_only_its_poc(self):
        plain = make_vuln(self.w.engagement, self.w.tester, poc="Chỉ có **mô tả** PoC.")
        self.assertEqual(self.cell(plain), "Chỉ có mô tả PoC.")

    def test_files_without_poc_text(self):
        bare = make_vuln(self.w.engagement, self.w.tester, poc="")
        only = attach(bare, "only.png")
        self.assertEqual(self.cell(bare), f"Tệp minh chứng:\n• only.png (PoC): {self.link(only)}")

    def test_a_poc_too_long_for_the_cell_is_cut_but_links_are_kept(self):
        Vulnerability.objects.filter(pk=self.vuln.pk).update(poc="x" * 40_000)
        value = self.cell(self.vuln)
        self.assertLessEqual(len(value), exports.CELL_LIMIT)
        self.assertIn(exports.TRUNCATED, value)
        self.assertTrue(value.endswith(self.link(self.general_file)))

    def test_file_names_are_text_not_formulas(self):
        bare = make_vuln(self.w.engagement, self.w.tester, poc="")
        attach(bare, "=HYPERLINK(1).png")
        self.as_user(self.w.lead)
        response = self.post(reverse("engagements:export", args=[self.w.engagement.pk]))
        sheet = load_workbook(io.BytesIO(response.content)).active
        cell = next(r for r in sheet.iter_rows(min_row=2) if r[CODE].value == bare.vuln_code)[POC]
        self.assertEqual(cell.data_type, "s")


class ExportLineCountTests(SimpleTestCase):
    def test_line_breaks_and_wrapping(self):
        self.assertEqual(exports.line_count("", 60), 1)
        self.assertEqual(exports.line_count("a\nb\n\nc", 10), 4)
        short, long = exports.line_count("từ " * 10, 60), exports.line_count("từ " * 100, 60)
        self.assertEqual(short, 1)
        self.assertGreaterEqual(long, 4)  # ~4 real lines of Times New Roman; the estimate must not be lower

    def test_words_longer_than_the_column_break_anywhere(self):
        url = "https://pay.example.com/" + "a" * 300
        self.assertGreater(exports.line_count(url, 32), 8)

    def test_upper_case_and_bold_need_more_room(self):
        text = "nghiêm trọng " * 6
        self.assertGreater(exports.line_count(text.upper(), 30), exports.line_count(text, 30))
        self.assertGreaterEqual(exports.line_count(text.upper(), 30, bold=True), exports.line_count(text.upper(), 30))


class SeverityColourTests(SimpleTestCase):
    """The Excel export repeats the light theme's severity colours; this keeps the two from drifting apart."""

    def light_theme_tokens(self):
        css = Path(finders.find("vulntrack/css/tokens.css")).read_text(encoding="utf-8")
        block = re.search(r':root, \[data-theme="light"\] \{(.*?)\n\}', css, re.S).group(1)
        return {m[1]: m[2].upper() for m in re.finditer(r"--sev-([a-z]+(?:-ink)?):\s*#([0-9a-fA-F]{6})", block)}

    def test_excel_severity_cells_use_the_light_theme_colours(self):
        tokens = self.light_theme_tokens()
        for level in ("critical", "high", "medium", "low"):
            self.assertEqual(exports.SEVERITY_STYLES[level], (tokens[level], tokens[f"{level}-ink"]), level)
