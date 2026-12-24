"""Account write operations. Lock order: users → applications → vulnerabilities (AGENTS.md §4.3)."""

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from apps.applications.models import COMPATIBLE_WORK_ROLES, ApplicationMember, AppRole
from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError
from apps.findings.models import CLOSED_STATUSES, Vulnerability

from . import emails
from .models import GlobalRole, User
from .tokens import read_email_token

ADMIN_LOCK_KEY = 74_201_901  # advisory lock serialising changes to the set of active admins


def email_in_use(email, exclude_user=None):
    qs = User.objects.filter(email__iexact=email)
    if exclude_user is not None:
        qs = qs.exclude(pk=exclude_user.pk)
    return qs.exists()


def email_domain_allowed(email):
    allowed = settings.REGISTRATION_ALLOWED_DOMAINS
    return not allowed or email.rsplit("@", 1)[-1].lower() in allowed


# ---------------------------------------------------------------------------
# Registration and email verification
# ---------------------------------------------------------------------------

def register(*, username, email, full_name, password):
    """Self-registration: developer role, no membership, unverified (authentication.md)."""
    email = email.strip().lower()
    if email_in_use(email):
        emails.send_registration_notice(email)
        return None
    with transaction.atomic():
        user = User.objects.create_user(
            username=username, email=email, full_name=full_name, password=password,
            global_role=GlobalRole.DEVELOPER,
        )
    emails.send_verification(user)
    return user


def confirm_email_token(token):
    """Apply a verification link. Returns (status, user) where status is ok|changed|invalid|taken."""
    parsed = read_email_token(token)
    if not parsed:
        return "invalid", None
    user_id, email = parsed
    with transaction.atomic():
        user = User.objects.select_for_update().filter(pk=user_id).first()
        if user is None or not user.is_active:
            return "invalid", None
        if user.email == email:
            if user.email_verified_at is None:
                user.email_verified_at = timezone.now()
                user.save(update_fields=["email_verified_at"])
            return "ok", user
        if user.pending_email == email:
            if email_in_use(email, exclude_user=user):
                return "taken", user
            old = user.email
            user.email = email
            user.pending_email = ""
            user.email_verified_at = timezone.now()
            user.session_epoch += 1  # AC-10: confirming a new email signs out old sessions
            user.save(update_fields=["email", "pending_email", "email_verified_at", "session_epoch"])
            record(user, "user.email_change", user, details={"from": old, "to": email})
            return "changed", user
    return "invalid", None


def request_email_change(user, new_email):
    new_email = new_email.strip().lower()
    if new_email == user.email:
        if user.pending_email:
            user.pending_email = ""
            user.save(update_fields=["pending_email"])
        return False
    if email_in_use(new_email, exclude_user=user):
        raise BusinessRuleError("Email đã được dùng cho tài khoản khác.", field="email")
    user.pending_email = new_email
    user.save(update_fields=["pending_email"])
    emails.send_verification(user, new_email)
    return True


def mark_verified_by_password_link(user):
    """Opening an invitation/reset link proves control of the mailbox."""
    if user.email_verified_at is None:
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])


# ---------------------------------------------------------------------------
# Admin operations
# ---------------------------------------------------------------------------

def _lock_user(pk):
    return User.objects.select_for_update().get(pk=pk)


def _protect_last_admin(target):
    """Block changes that would leave no active, verified admin able to sign in."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [ADMIN_LOCK_KEY])
    others = (
        User.objects.filter(global_role=GlobalRole.ADMIN, is_active=True, email_verified_at__isnull=False)
        .exclude(pk=target.pk)
        .exclude(password__startswith="!")
    )
    if not others.exists():
        raise BusinessRuleError("Không thể vô hiệu hóa hoặc hạ quyền Admin hoạt động cuối cùng.")


def impact_summary(user):
    memberships = list(
        ApplicationMember.objects.filter(user=user).select_related("application").order_by("application__app_code")
    )
    open_assignments = Vulnerability.objects.filter(assigned_to=user).exclude(status__in=CLOSED_STATUSES).count()
    return {"memberships": memberships, "open_assignments": open_assignments}


def unassign_open(user, application_id=None):
    """Drop the user's assignment on non-closed reports (deactivation, lost maintainer role)."""
    qs = Vulnerability.objects.select_for_update().filter(assigned_to=user).exclude(status__in=CLOSED_STATUSES)
    if application_id is not None:
        qs = qs.filter(application_id=application_id)
    count = 0
    for vuln in qs.order_by("id"):
        vuln.assigned_to = None
        vuln.revision += 1
        vuln.updated_at = timezone.now()
        vuln.save(update_fields=["assigned_to", "revision", "updated_at"])
        count += 1
    return count


def create_user(actor, *, username, email, full_name, global_role, password=None, request=None):
    """Create an account by invitation (DEC-17) or, when the admin sets a password, ready to use (DEC-37).

    Returns (user, sent): sent is None when no invitation was needed.
    """
    with transaction.atomic():
        if email_in_use(email):
            raise BusinessRuleError("Email đã được dùng cho tài khoản khác.", field="email")
        if User.objects.filter(username__iexact=username).exists():
            raise BusinessRuleError("Tên đăng nhập đã tồn tại.", field="username")
        # The admin vouches for the address, so it counts as verified without a mailbox round trip.
        user = User.objects.create_user(
            username=username, email=email, full_name=full_name, password=password, global_role=global_role,
            email_verified_at=timezone.now() if password else None,
        )
        record(actor, "user.create", user, request=request,
               details={"role": global_role, "activation": "password" if password else "invite"})
    if password:
        return user, None
    return user, emails.send_invitation(user, invited_by=actor)


def resend_invitation(actor, user, request=None):
    record(actor, "user.invite", user, request=request)
    return emails.send_invitation(user, invited_by=actor)


def update_user(actor, user_id, *, full_name, email, global_role, request=None):
    """Admin edit. Email changes follow the same verification flow as the profile (manage-users.md)."""
    email_pending = False
    with transaction.atomic():
        user = _lock_user(user_id)
        if user.full_name != full_name:
            user.full_name = full_name
            user.save(update_fields=["full_name"])
            record(actor, "user.update", user, details={"full_name": full_name}, request=request)
        if global_role != user.global_role:
            _change_role_locked(actor, user, global_role, request)
    if email.strip().lower() != user.email:
        email_pending = request_email_change(user, email)
    return user, email_pending


def _change_role_locked(actor, user, new_role, request):
    if user.global_role == GlobalRole.ADMIN and new_role != GlobalRole.ADMIN:
        _protect_last_admin(user)
    old_role = user.global_role
    user.global_role = new_role
    user.save(update_fields=["global_role"])
    allowed = COMPATIBLE_WORK_ROLES[new_role]
    revoked = list(
        ApplicationMember.objects.select_for_update()
        .filter(user=user)
        .exclude(app_role=AppRole.OWNER)
        .exclude(app_role__in=allowed)
        .values_list("application__app_code", "app_role")
    )
    ApplicationMember.objects.filter(user=user).exclude(app_role=AppRole.OWNER).exclude(app_role__in=allowed).delete()
    dropped = 0
    if new_role != GlobalRole.DEVELOPER:
        dropped = unassign_open(user)
    record(actor, "user.role_change", user, request=request, details={
        "from": old_role, "to": new_role, "revoked": [f"{c}:{r}" for c, r in revoked], "unassigned": dropped,
    })


def set_active(actor, user_id, active, request=None):
    with transaction.atomic():
        user = _lock_user(user_id)
        if user.is_active == active:
            return user, 0
        dropped = 0
        if not active:
            if user.pk == actor.pk:
                raise BusinessRuleError("Không thể tự vô hiệu hóa tài khoản của mình.")
            if user.global_role == GlobalRole.ADMIN:
                _protect_last_admin(user)
            dropped = unassign_open(user)
        user.is_active = active
        user.session_epoch += 1  # deactivation revokes sessions; reactivation requires a new login
        user.save(update_fields=["is_active", "session_epoch"])
        record(actor, "user.activate" if active else "user.deactivate", user, request=request,
               details={"unassigned": dropped})
    return user, dropped
