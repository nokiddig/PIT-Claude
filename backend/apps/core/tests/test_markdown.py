from django.test import SimpleTestCase

from apps.core import markdown

UUID = "0b8f6c1e-4f6a-4d61-9a43-2a1d6f0e9b11"


class MarkdownTests(SimpleTestCase):
    def test_raw_html_is_not_rendered(self):
        html = markdown.render("<script>alert(1)</script><img src=x onerror=alert(1)>")
        # The input survives only as escaped text: no element, so no attribute can run.
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)

    def test_javascript_links_are_dropped(self):
        html = markdown.render("[bấm](javascript:alert(1))")
        self.assertNotIn("<a", html)  # left as plain text, never a link
        self.assertNotIn("<a", markdown.render('<a href="javascript:x">a</a>'))  # raw HTML stays text

    def test_links_get_safe_rel(self):
        html = markdown.render("[tài liệu](https://example.com/a)")
        self.assertIn('rel="noopener noreferrer nofollow"', html)

    def test_only_https_or_attachment_images(self):
        self.assertIn('src="https://example.com/a.png"', markdown.render("![a](https://example.com/a.png)"))
        self.assertIn(f'src="/attachments/{UUID}/content"', markdown.render(f"![a](/attachments/{UUID}/content)"))
        for src in ("http://example.com/a.png", "/static/x.png", "data:image/png;base64,AAAA", "//evil.io/a.png"):
            html = markdown.render(f"![a]({src})")
            self.assertNotIn("<img", html, src)

    def test_code_blocks_keep_language_class_only(self):
        html = markdown.render("```python\nprint(1)\n```")
        self.assertIn('class="language-python"', html)

    def test_attachment_ids_are_collected(self):
        text = f"![a](/attachments/{UUID.upper()}/content) và /attachments/{UUID}/content"
        self.assertEqual(markdown.attachment_ids(text), {UUID})


class PlainTextTests(SimpleTestCase):
    """Exports show what the preview shows, without Markdown syntax."""

    def test_markdown_syntax_is_removed_like_the_preview(self):
        source = (
            "## Bước tái hiện\n\n"
            "Gửi **request** tới `/api/pay` theo [tài liệu](https://docs.example.com/a) &amp; kiểm tra\n"
            "kết quả.  \nDòng mới\n\n"
            "- Mục *một*\n- Mục ~~hai~~\n  1. Con\n\n"
            "> Trích dẫn\n\n"
            "| Tham số | Giá trị |\n|---|---|\n| id | 1 |\n\n"
            "```http\nGET /x HTTP/1.1\nHost: a\n```\n\n"
            f"![Ảnh lỗi](/attachments/{UUID}/content)"
        )
        self.assertEqual(markdown.to_plain_text(source), "\n".join([
            "Bước tái hiện",
            "",
            "Gửi request tới /api/pay theo tài liệu (https://docs.example.com/a) & kiểm tra kết quả.",
            "Dòng mới",
            "",
            "• Mục một",
            "• Mục hai",
            "   1. Con",
            "",
            "Trích dẫn",
            "",
            "Tham số | Giá trị",
            "id | 1",
            "",
            "GET /x HTTP/1.1",
            "Host: a",
            "",
            "[Ảnh: Ảnh lỗi]",
        ]))

    def test_link_equal_to_its_text_is_not_repeated(self):
        self.assertEqual(markdown.to_plain_text("Xem <https://a.example.com/x>"), "Xem https://a.example.com/x")

    def test_raw_html_and_escapes_stay_as_the_preview_shows_them(self):
        self.assertEqual(markdown.to_plain_text("<b>x</b> \\*y\\*"), "<b>x</b> *y*")

    def test_empty(self):
        self.assertEqual(markdown.to_plain_text(""), "")
        self.assertEqual(markdown.to_plain_text(None), "")
