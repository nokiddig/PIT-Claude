from django.test import TestCase
from django.urls import reverse

from apps.core.context_processors import NAV_COOKIE
from apps.core.tests.factories import make_user

HOST = {"HTTP_HOST": "localhost"}
TOGGLE = 'data-nav-toggle aria-controls="sidebar" aria-expanded="{}"'


class SidebarToggleTests(TestCase):
    """The collapsed state is rendered by the server so the sidebar does not flash open on every page load."""

    def setUp(self):
        self.client.force_login(make_user("developer"))

    def home(self):
        return self.client.get(reverse("core:home"), **HOST)

    def test_sidebar_is_expanded_by_default(self):
        page = self.home()
        self.assertContains(page, '<div class="shell">')
        self.assertContains(page, TOGGLE.format("true"))

    def test_collapsed_preference_is_rendered(self):
        self.client.cookies[NAV_COOKIE] = "collapsed"
        page = self.home()
        self.assertContains(page, '<div class="shell nav-collapsed">')
        self.assertContains(page, TOGGLE.format("false"))

    def test_unknown_cookie_value_is_ignored(self):
        self.client.cookies[NAV_COOKIE] = '"><b>x</b>'
        page = self.home()
        self.assertContains(page, '<div class="shell">')
        self.assertNotContains(page, "<b>x</b>")
