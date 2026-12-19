from django.test import TestCase
from django.urls import reverse

from apps.core.tests.factories import World

HOST = {"HTTP_HOST": "localhost"}
OVERDUE_SEARCH = reverse("core:search") + "?type=vulnerabilities&amp;overdue=1"


class InternalHomeLayoutTests(TestCase):
    def setUp(self):
        self.w = World()

    def home(self, user):
        self.client.force_login(user)
        return self.client.get(reverse("core:home"), **HOST)

    def test_team_queue_panel_is_gone(self):
        page = self.home(self.w.lead)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "Hàng chờ của nhóm")
        self.assertNotContains(page, 'class="queue')

    def test_report_lists_come_in_order_overdue_retest_drafts(self):
        html = self.home(self.w.lead).content.decode()
        positions = [html.index(f"{title}</h2>") for title in
                     ("Quá hạn", "Chờ retest", "Nháp gần đây", "Engagement đang diễn ra")]
        self.assertEqual(positions, sorted(positions))

    def test_overdue_panel_links_to_the_full_overdue_search(self):
        # The removed queue tile was the only way from the home page to every overdue report.
        html = self.home(self.w.lead).content.decode()
        head = html[html.index("Quá hạn</h2>"):]
        head = head[:head.index("</div>")]
        self.assertIn(OVERDUE_SEARCH, head)

    def test_admin_and_pentester_get_the_same_layout(self):
        for user in (self.w.admin, self.w.tester):
            with self.subTest(user=user.username):
                page = self.home(user)
                self.assertNotContains(page, "Hàng chờ của nhóm")
                self.assertContains(page, "Quá hạn</h2>")


class DeveloperHomeTests(TestCase):
    def test_developer_home_is_unchanged(self):
        w = World()
        self.client.force_login(w.viewer)
        page = self.client.get(reverse("core:home"), **HOST)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "Nháp gần đây")
        self.assertNotContains(page, "Chờ retest</h2>")
