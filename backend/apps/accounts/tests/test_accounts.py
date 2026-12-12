from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.accounts import services
from apps.accounts.forms import RegisterForm
from apps.accounts.models import User
from apps.accounts.tokens import make_email_token
from apps.core.exceptions import BusinessRuleError
from apps.core.tests.factories import PASSWORD, World, make_user

HOST = {"HTTP_HOST": "localhost"}


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()  # rate-limit counters live in the cache

    def login(self, identifier, password=PASSWORD):
        return self.client.post(reverse("accounts:login"), {"identifier": identifier, "password": password}, **HOST)

    def test_login_by_username_or_verified_email(self):
        user = make_user("pentester")
        self.assertEqual(self.login(user.username.upper()).status_code, 302)
        self.client.logout()
        self.assertEqual(self.login(user.email).status_code, 302)

    def test_unverified_account_cannot_sign_in(self):
        user = make_user("developer", verified=False)
        response = self.login(user.username)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["show_resend"])

    def test_inactive_account_cannot_sign_in(self):
        user = make_user("developer", active=False)
        self.assertEqual(self.login(user.username).status_code, 200)

    def test_rate_limit_after_repeated_failures(self):
        user = make_user("developer")
        for _ in range(10):
            self.login(user.username, "sai-mat-khau")
        response = self.login(user.username)  # correct password, but locked for 15 minutes
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Quá nhiều lần")

    def test_open_redirect_is_ignored(self):
        user = make_user("developer")
        response = self.client.post(reverse("accounts:login"), {
            "identifier": user.username, "password": PASSWORD, "next": "https://evil.example/"}, **HOST)
        self.assertEqual(response["Location"], reverse("core:home"))


class AccountLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.w = World()

    def test_deactivation_ends_existing_sessions_and_unassigns(self):
        self.client.force_login(self.w.maint)
        self.assertEqual(self.client.get(reverse("core:home"), **HOST).status_code, 200)
        _, dropped = services.set_active(self.w.admin, self.w.maint.pk, False)
        self.assertEqual(dropped, 1)
        response = self.client.get(reverse("core:home"), **HOST)
        self.assertEqual(response.status_code, 302)
        self.w.new.refresh_from_db()
        self.assertIsNone(self.w.new.assigned_to)

    def test_last_admin_cannot_be_deactivated(self):
        other_admin = make_user("admin")
        services.set_active(other_admin, self.w.admin.pk, False)
        with self.assertRaises(BusinessRuleError):
            services.set_active(self.w.admin, other_admin.pk, False)

    def test_admin_cannot_deactivate_self(self):
        with self.assertRaises(BusinessRuleError):
            services.set_active(self.w.admin, self.w.admin.pk, False)


@override_settings(REGISTRATION_OPEN=True, REGISTRATION_ALLOWED_DOMAINS=[])
class RegistrationTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_registration_creates_unverified_developer_without_membership(self):
        user = services.register(username="new.dev", email="New.Dev@example.com", full_name="Dev Mới",
                                 password="Mot-mat-khau-dai-123")
        self.assertEqual(user.global_role, "developer")
        self.assertIsNone(user.email_verified_at)
        self.assertEqual(user.email, "new.dev@example.com")
        self.assertFalse(user.memberships.exists())
        self.assertEqual(len(mail.outbox), 1)

    def test_existing_email_is_not_revealed(self):
        existing = make_user("developer")
        result = services.register(username="other", email=existing.email.upper(), full_name="X",
                                   password="Mot-mat-khau-dai-123")
        self.assertIsNone(result)
        self.assertEqual(User.objects.filter(email__iexact=existing.email).count(), 1)

    def test_verification_link_verifies_email(self):
        user = make_user("developer", verified=False)
        response = self.client.get(reverse("accounts:verify_email", args=[make_email_token(user, user.email)]),
                                   **HOST)
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertIsNotNone(user.email_verified_at)


class PasswordPolicyTests(TestCase):
    """DEC-15: mật khẩu tối thiểu 8 ký tự, dùng chung cho đăng ký, đặt lại/đặt lần đầu và đổi mật khẩu."""

    EIGHT = "Kx7#mQ2p"

    def setUp(self):
        cache.clear()

    def open_reset_form(self, user):
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        url = reverse("accounts:password_reset_confirm", args=[uid, default_token_generator.make_token(user)])
        return self.client.get(url, follow=True, **HOST)  # Django moves the token into the session

    def submit_reset(self, user, password):
        form_url = self.open_reset_form(user).redirect_chain[-1][0]
        return self.client.post(form_url, {"new_password1": password, "new_password2": password}, **HOST)

    def test_reset_page_states_eight_characters(self):
        self.assertContains(self.open_reset_form(make_user("developer")), "tối thiểu 8 ký tự")

    def test_reset_accepts_eight_characters(self):
        user = make_user("developer")
        response = self.submit_reset(user, self.EIGHT)
        self.assertRedirects(response, reverse("accounts:password_reset_complete"), fetch_redirect_response=False)
        user.refresh_from_db()
        self.assertTrue(user.check_password(self.EIGHT))

    def test_reset_rejects_seven_characters(self):
        user = make_user("developer")
        response = self.submit_reset(user, self.EIGHT[:7])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        user.refresh_from_db()
        self.assertTrue(user.check_password(PASSWORD))

    def test_registration_accepts_eight_characters(self):
        form = RegisterForm(data={"full_name": "Dev Mới", "username": "new.dev", "email": "new.dev@example.com",
                                  "password1": self.EIGHT, "password2": self.EIGHT})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIn("8 ký tự", form.fields["password1"].help_text)


class AppearanceTests(TestCase):
    def test_theme_is_saved_on_account(self):
        user = make_user("developer")
        self.client.force_login(user)
        response = self.client.post(reverse("accounts:appearance"),
                                    {"ui_theme": "dark", "ui_density": "compact"}, **HOST)
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertEqual((user.ui_theme, user.ui_density), ("dark", "compact"))
        page = self.client.get(reverse("core:home"), **HOST)
        self.assertContains(page, 'data-theme="dark"')

    def test_unknown_theme_rejected(self):
        user = make_user("developer")
        self.client.force_login(user)
        self.client.post(reverse("accounts:appearance"), {"ui_theme": "neon", "ui_density": "compact"}, **HOST)
        user.refresh_from_db()
        self.assertEqual(user.ui_theme, "system")

    def test_profile_of_unrelated_user_is_404(self):
        w = World()
        self.client.force_login(w.maint)
        url = reverse("accounts:profile_detail", args=[w.dev_out.pk])
        self.assertEqual(self.client.get(url, **HOST).status_code, 404)
        url = reverse("accounts:profile_detail", args=[w.tester.pk])
        self.assertEqual(self.client.get(url, **HOST).status_code, 200)
