"""Admin creates an account either by invitation (DEC-17) or with a password set right away (DEC-37)."""

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.audit.models import AuditEvent
from apps.core.tests.factories import World

HOST = {"HTTP_HOST": "localhost"}
GOOD_PASSWORD = "Lab-Vuln-2026"


class AdminCreateUserTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def setUp(self):
        cache.clear()  # login rate-limit counters live in the cache

    def post(self, **overrides):
        data = {
            "username": "dev.moi", "email": "dev.moi@example.com", "full_name": "Dev Mới",
            "global_role": "developer", "activation": "password",
            "password1": GOOD_PASSWORD, "password2": GOOD_PASSWORD,
        }
        data.update(overrides)
        return self.client.post(reverse("vtadmin:user_create"), data, **HOST)

    def created(self):
        return User.objects.filter(username="dev.moi").first()

    def test_anonymous_is_sent_to_login(self):
        response = self.post()
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertIsNone(self.created())

    def test_non_admin_is_forbidden(self):
        for user in (self.w.lead, self.w.tester, self.w.maint):
            self.client.force_login(user)
            self.assertEqual(self.post().status_code, 403)
        self.assertIsNone(self.created())

    def test_form_offers_both_choices_with_invitation_by_default(self):
        self.client.force_login(self.w.admin)
        response = self.client.get(reverse("vtadmin:user_create"), **HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"]["activation"].value(), "invite")
        self.assertContains(response, "Đặt mật khẩu ngay")
        self.assertContains(response, 'data-show-for="activation=password"')

    def test_admin_sets_password_and_account_signs_in_immediately(self):
        self.client.force_login(self.w.admin)
        response = self.post()
        user = self.created()
        self.assertRedirects(response, reverse("vtadmin:user_edit", args=[user.pk]), fetch_redirect_response=False)
        self.assertTrue(user.check_password(GOOD_PASSWORD))
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(mail.outbox, [])  # no invitation
        event = AuditEvent.objects.get(action="user.create", object_id=user.pk)
        self.assertEqual(event.details, {"role": "developer", "activation": "password"})

        self.client.logout()
        login = self.client.post(reverse("accounts:login"),
                                 {"identifier": "dev.moi@example.com", "password": GOOD_PASSWORD}, **HOST)
        self.assertEqual(login.status_code, 302)
        self.assertEqual(login["Location"], reverse("core:home"))

    def test_invitation_flow_is_unchanged(self):
        self.client.force_login(self.w.admin)
        self.post(activation="invite", password1="", password2="")
        user = self.created()
        self.assertFalse(user.has_usable_password())
        self.assertIsNone(user.email_verified_at)
        self.assertEqual([m.to for m in mail.outbox], [["dev.moi@example.com"]])
        event = AuditEvent.objects.get(action="user.create", object_id=user.pk)
        self.assertEqual(event.details, {"role": "developer", "activation": "invite"})

    def test_password_typed_before_switching_to_invitation_is_ignored(self):
        self.client.force_login(self.w.admin)
        self.post(activation="invite")
        user = self.created()
        self.assertFalse(user.has_usable_password())
        self.assertIsNone(user.email_verified_at)
        self.assertEqual(len(mail.outbox), 1)

    def test_password_choice_requires_a_valid_matching_password(self):
        self.client.force_login(self.w.admin)
        cases = [
            ({"password1": "", "password2": ""}, "password1"),
            ({"password1": GOOD_PASSWORD, "password2": ""}, "password2"),
            ({"password2": "Khac-hoan-toan-99"}, "password2"),
            ({"password1": "12345678", "password2": "12345678"}, "password1"),  # too common, numeric
            ({"password1": "dev.moi.example", "password2": "dev.moi.example"}, "password1"),  # like the email
        ]
        for data, field in cases:
            with self.subTest(data=data):
                response = self.post(**data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertContains(response, 'value="dev.moi"')  # typed data is kept
        self.assertIsNone(self.created())
        self.assertEqual(mail.outbox, [])
