from django.contrib.auth.backends import ModelBackend

from .models import User


class UsernameOrEmailBackend(ModelBackend):
    """Sign in with username, or with the verified primary email (authentication.md)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        ident = username.strip()
        if "@" in ident:
            user = User.objects.filter(email__iexact=ident, email_verified_at__isnull=False).first()
        else:
            user = User.objects.filter(username__iexact=ident).first()
        if user is None:
            User().set_password(password)  # equalise timing with the found-user path
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
