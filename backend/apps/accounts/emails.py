import logging

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse

from .tokens import make_email_token, password_link_parts

log = logging.getLogger(__name__)


def _send(subject, body, to):
    """Send and report success. SMTP outages must not break business pages."""
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to], fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 - any transport error is reported to the user as "not sent"
        log.exception("email delivery failed (subject=%s)", subject)
        return False


def send_verification(user, email=None):
    email = email or user.email
    link = settings.SITE_URL + reverse("accounts:verify_email", args=[make_email_token(user, email)])
    body = (
        f"Xin chào {user.full_name},\n\n"
        f"Xác nhận địa chỉ email {email} cho tài khoản Vulntrack '{user.username}' bằng liên kết sau "
        f"(hiệu lực 72 giờ):\n\n{link}\n\n"
        "Nếu bạn không yêu cầu, hãy bỏ qua email này."
    )
    return _send("Vulntrack · Xác minh email", body, email)


def send_invitation(user, invited_by=None):
    uid, token = password_link_parts(user)
    link = settings.SITE_URL + reverse("accounts:password_reset_confirm", args=[uid, token])
    who = f" bởi {invited_by.full_name}" if invited_by else ""
    body = (
        f"Xin chào {user.full_name},\n\n"
        f"Tài khoản Vulntrack '{user.username}' đã được tạo{who}. "
        f"Đặt mật khẩu và kích hoạt tài khoản tại (hiệu lực 72 giờ):\n\n{link}\n"
    )
    return _send("Vulntrack · Lời mời tham gia", body, user.email)


def send_registration_notice(email):
    """Someone tried to register an email that already has an account (no enumeration in UI)."""
    link = settings.SITE_URL + reverse("accounts:password_reset")
    body = (
        "Có người vừa đăng ký Vulntrack bằng địa chỉ email này, nhưng email đã gắn với một tài khoản.\n"
        f"Nếu bạn quên mật khẩu, đặt lại tại: {link}\n"
    )
    return _send("Vulntrack · Email đã được đăng ký", body, email)
