from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

EMAIL_SALT = "vulntrack.verify-email"


def make_email_token(user, email):
    return signing.dumps({"u": str(user.pk), "e": email.lower()}, salt=EMAIL_SALT)


def read_email_token(token):
    """Return (user_id, email) or None when the token is forged or expired."""
    try:
        data = signing.loads(token, salt=EMAIL_SALT, max_age=settings.EMAIL_VERIFICATION_MAX_AGE)
    except signing.BadSignature:
        return None
    return data.get("u"), data.get("e")


def password_link_parts(user):
    return urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)
