"""Four cases per endpoint (AGENTS.md step 4): anonymous, out of scope (404), visible but read-only (403), allowed."""

import io

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.core.tests.factories import World, make_comment, make_vuln
from apps.findings import exports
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
