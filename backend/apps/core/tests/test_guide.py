import re

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.tests.factories import make_user

HOST = {"HTTP_HOST": "localhost"}
GUIDE = reverse("core:guide")


class GuideAccessTests(TestCase):
    """The guide is linked from the sign-in page, so it must open without an account; it holds no data."""

    def test_anonymous_visitor_gets_the_public_layout(self):
        page = self.client.get(GUIDE, **HOST)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Quick Guide")
        self.assertContains(page, 'id="guide-lifecycle"')
        self.assertNotContains(page, 'id="sidebar"')
        self.assertContains(page, f'href="{reverse("accounts:login")}"')

    def test_signed_in_user_sees_it_inside_the_app_with_their_role(self):
        for role, label in (("lead", "Lead"), ("pentester", "Pentester"), ("developer", "Developer")):
            with self.subTest(role=role):
                self.client.force_login(make_user(role))
                page = self.client.get(GUIDE, **HOST)
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, 'id="sidebar"')
                self.assertContains(page, f'id="role-{role}" class="guide-role is-you"')
                self.assertContains(page, f"Bạn đang dùng vai trò <strong>{label}</strong>")
                self.client.logout()

    def test_no_admin_section(self):
        """The Admin card and admin-only screen notes were removed at the owner's request (DEC-31)."""
        pages = [self.client.get(GUIDE, **HOST)]
        self.client.force_login(make_user("admin"))
        pages.append(self.client.get(GUIDE, **HOST))
        for page in pages:
            self.assertNotContains(page, 'id="role-admin"')
            self.assertNotContains(page, "nhóm Quản trị")
        # An admin still sees their role, without a link to a section that no longer exists.
        self.assertContains(pages[1], "Bạn đang dùng vai trò <strong>Admin</strong>.</span>")
        self.assertNotContains(pages[1], 'href="#role-')

    def test_only_safe_methods(self):
        self.assertEqual(self.client.post(GUIDE, **HOST).status_code, 405)

    def test_page_has_no_inline_script(self):
        # CSP is script-src 'self': every <script> must load a file.
        html = self.client.get(GUIDE, **HOST).content.decode()
        self.assertTrue(all("src=" in tag for tag in re.findall(r"<script\b[^>]*>", html)))
        self.assertNotRegex(html, r"\son[a-z]+=")

    @override_settings(ATTACHMENT_MAX_BYTES=7 * 1024 * 1024)
    def test_upload_limit_comes_from_settings(self):
        self.assertContains(self.client.get(GUIDE, **HOST), "tối đa 7 MB")

    @override_settings(REGISTRATION_OPEN=False)
    def test_closed_registration_is_described(self):
        page = self.client.get(GUIDE, **HOST)
        self.assertNotContains(page, reverse("accounts:register"))
        self.assertContains(page, "Admin tạo tài khoản")


class GuideEntryPointTests(TestCase):
    def test_sign_in_page_links_to_the_guide(self):
        self.assertContains(self.client.get(reverse("accounts:login"), **HOST), f'href="{GUIDE}"')

    def test_sidebar_links_to_the_guide_and_marks_it_current(self):
        self.client.force_login(make_user("developer"))
        home = self.client.get(reverse("core:home"), **HOST).content.decode()
        foot = home[home.index('<div class="sidebar__foot">'):]
        self.assertIn(f'href="{GUIDE}"', foot[:foot.index("</div>")])
        self.assertContains(self.client.get(GUIDE, **HOST), f'href="{GUIDE}" aria-current="page"')
