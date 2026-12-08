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
