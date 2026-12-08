from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from apps.applications.models import ApplicationMember, RecordStatus
from apps.core import ratelimit
from apps.core.context_processors import THEME_COOKIE
from apps.core.exceptions import BusinessRuleError
from apps.core.http import client_ip, login_required
from apps.core.permissions import can_view_profile, member_application_ids

from . import emails, services
from .forms import (
    AppearanceForm,
    LoginForm,
    ProfileForm,
    RegisterForm,
    ResendVerificationForm,
    VtPasswordChangeForm,
    VtSetPasswordForm,
)
from .models import Theme, User

LOGIN_LIMIT, LOGIN_WINDOW = 10, 15 * 60


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:home")
    form = LoginForm(request, data=request.POST or None)
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        ident = (request.POST.get("identifier") or "").strip().lower()
        key = f"{client_ip(request)}:{ident}"
        if not ratelimit.hit("login", key, LOGIN_LIMIT, LOGIN_WINDOW):
            form.add_error(None, "Quá nhiều lần đăng nhập thất bại. Thử lại sau 15 phút.")
        elif form.is_valid():
            ratelimit.reset("login", key)
            login(request, form.user)
            if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()},
                                                   require_https=request.is_secure()):
                next_url = ""
            return redirect(next_url or "core:home")
    return render(request, "accounts/login.html", {
        "form": form, "next": next_url, "show_resend": bool(form.unverified_user),
    })


@require_POST
def logout_view(request):
    logout(request)
    return redirect("accounts:login")


@require_http_methods(["GET", "POST"])
def register_view(request):
    if not settings.REGISTRATION_OPEN:
        return render(request, "accounts/register_closed.html", status=403)
    if request.user.is_authenticated:
        return redirect("core:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST":
        if not ratelimit.hit("register", client_ip(request), 10, 3600):
            form.add_error(None, "Quá nhiều yêu cầu đăng ký từ địa chỉ này. Thử lại sau.")
        elif form.is_valid():
            data = form.cleaned_data
            services.register(username=data["username"], email=data["email"], full_name=data["full_name"],
                              password=data["password1"])
            # Same response whether or not the email already existed (review B-05).
            request.session["registered_email"] = data["email"]
            return redirect("accounts:register_done")
    return render(request, "accounts/register.html", {"form": form})


def register_done(request):
    return render(request, "accounts/register_done.html", {"email": request.session.get("registered_email", "")})


def verify_email(request, token):
    status, user = services.confirm_email_token(token)
    if status == "changed" and request.user.is_authenticated and request.user.pk == user.pk:
        logout(request)  # AC-10: old sessions end once the new email is confirmed
    return render(request, "accounts/verify_result.html", {"status": status, "verified_user": user},
                  status=200 if status in ("ok", "changed") else 400)


@require_http_methods(["GET", "POST"])
def resend_verification(request):
    form = ResendVerificationForm(request.POST or None)
    sent = False
    if request.method == "POST" and form.is_valid():
        ident = form.cleaned_data["identifier"].strip()
        if ratelimit.hit("resend", f"{client_ip(request)}:{ident.lower()}", 3, 3600):
            user = (User.objects.filter(email__iexact=ident).first() if "@" in ident
                    else User.objects.filter(username__iexact=ident).first())
            if user and user.is_active and not user.is_verified:
                emails.send_verification(user)
        sent = True  # neutral answer: do not reveal whether the account exists
    return render(request, "accounts/resend_verification.html", {"form": form, "sent": sent})


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/email/password_reset.txt"
    subject_template_name = "accounts/email/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")
    extra_email_context = {"site_url": settings.SITE_URL}

    def form_valid(self, form):
        if not ratelimit.hit("pwreset", client_ip(self.request), 10, 3600):
            return redirect(self.success_url)
        return super().form_valid(form)


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    """Used for both password reset and the admin invitation (review D-01)."""

    template_name = "accounts/password_reset_confirm.html"
    form_class = VtSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")

    def form_valid(self, form):
        response = super().form_valid(form)
        services.mark_verified_by_password_link(form.user)
        return response


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

@login_required
def profile_detail(request, pk=None):
    target = request.user if pk is None else get_object_or_404(User, pk=pk)
    if not can_view_profile(request.user, target):
        raise Http404
    is_self = target.pk == request.user.pk
    memberships = ApplicationMember.objects.filter(user=target, application__status=RecordStatus.ACTIVE)
    if not (is_self or request.user.is_admin):
        memberships = memberships.filter(application_id__in=member_application_ids(request.user))
    return render(request, "accounts/profile_detail.html", {
        "target": target, "is_self": is_self,
        "memberships": memberships.select_related("application").order_by("application__app_code"),
    })


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    user = request.user
    form = ProfileForm(user, request.POST or None,
                       initial={"full_name": user.full_name, "email": user.pending_email or user.email})
    if request.method == "POST" and form.is_valid():
        user.full_name = form.cleaned_data["full_name"]
        user.save(update_fields=["full_name"])
        try:
            if services.request_email_change(user, form.cleaned_data["email"]):
                messages.info(request, f"Đã gửi liên kết xác minh tới {user.pending_email}. "
                                       "Email hiện tại vẫn dùng được đến khi bạn xác minh.")
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
            return render(request, "accounts/profile_edit.html", {"form": form})
        messages.success(request, "Đã lưu hồ sơ.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def password_change(request):
    form = VtPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "Đã đổi mật khẩu.")
        return redirect("accounts:profile")
    return render(request, "accounts/password_change.html", {"form": form})


@require_http_methods(["GET", "POST"])
def appearance(request):
    """Theme picker. Signed-in users store it on the account; visitors in a cookie (login page)."""
    user = request.user if request.user.is_authenticated else None
    initial = {"ui_theme": user.ui_theme if user else request.COOKIES.get(THEME_COOKIE, Theme.SYSTEM),
               "ui_density": user.ui_density if user else "comfortable"}
    form = AppearanceForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        back = request.POST.get("next") or ""
        if not url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}):
            back = ""
        if user:
            user.ui_theme = form.cleaned_data["ui_theme"]
            user.ui_density = form.cleaned_data["ui_density"]
            user.save(update_fields=["ui_theme", "ui_density"])
            if not back:
                messages.success(request, "Đã áp dụng giao diện.")
        response = redirect(back or "accounts:appearance")
        response.set_cookie(THEME_COOKIE, form.cleaned_data["ui_theme"], max_age=365 * 86400,
                            samesite="Lax", secure=settings.SECURE_COOKIES, httponly=True)
        return response
    if user is None:
        return redirect("accounts:login")
    return render(request, "accounts/appearance.html", {"form": form})
