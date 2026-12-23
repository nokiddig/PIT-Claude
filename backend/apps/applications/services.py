from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.accounts.models import GlobalRole, User
from apps.accounts.services import unassign_open
from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import AppAccess

from .models import COMPATIBLE_WORK_ROLES, DEVELOPER_ROLES, Application, ApplicationMember, AppRole, RecordStatus

ROLE_FOR_GLOBAL = {GlobalRole.LEAD: AppRole.LEAD, GlobalRole.PENTESTER: AppRole.PENTESTER}


def create_application(actor, data, request=None):
    with transaction.atomic():
        if Application.objects.filter(app_code__iexact=data["app_code"]).exists():
            raise BusinessRuleError("Mã application đã tồn tại.", field="app_code")
        app = Application.objects.create(**data)
        record(actor, "application.create", app, request=request)
    return app


def update_application(actor, app, data, request=None):
    """Admin (admin area or workspace) or a Lead coordinating the application (DEC-32)."""
    with transaction.atomic():
        actor, app = _lock_user_and_app(actor.pk, app.pk)
        # The admin area also edits archived applications, which AppAccess treats as out of scope.
        is_live_admin = actor.is_active and actor.is_admin
        if not (is_live_admin or AppAccess(actor, app).can_edit_application):
            raise PermissionDenied
        changed = {}
        for field in ("name", "description", "owner_team", "criticality"):  # app_code stays fixed
            if getattr(app, field) != data[field]:
                changed[field] = data[field]
                setattr(app, field, data[field])
        if changed:
            app.save()
            record(actor, "application.update", app, details={"fields": sorted(changed)}, request=request)
    return app


def set_application_status(actor, app, status, request=None):
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=app.pk)
        if app.status != status:
            app.status = status
            app.save(update_fields=["status", "updated_at"])
            action = "application.archive" if status == RecordStatus.ARCHIVED else "application.restore"
            record(actor, action, app, request=request)
    return app


def _lock_user_and_app(user_id, app_id):
    user = User.objects.select_for_update().get(pk=user_id)
    app = Application.objects.select_for_update().get(pk=app_id)
    return user, app


def grant_membership(actor, app_id, *, email, app_role, request=None):
    """Add a member by full, normalised email (access-control.md "Thêm thành viên").

    Admin: owner or any work role compatible with the account's global role.
    Lead (coordinator on the application): developer roles only.
    """
    email = (email or "").strip().lower()
    target = User.objects.filter(email__iexact=email).first()
    if target is None or not target.is_active or not target.is_verified:
        raise BusinessRuleError(
            "Không tìm thấy tài khoản đang hoạt động, đã xác minh với email này.", field="email"
        )
    with transaction.atomic():
        actor = User.objects.select_for_update().get(pk=actor.pk)
        target, app = _lock_user_and_app(target.pk, app_id)
        access = AppAccess(actor, app)
        if not access.can_view:
            raise PermissionDenied
        if app_role == AppRole.OWNER:
            if not access.can_add_owner:
                raise PermissionDenied
        elif app_role in DEVELOPER_ROLES:
            if not access.can_add_developer:
                raise PermissionDenied
        elif not actor.is_admin:
            raise PermissionDenied

        if app_role != AppRole.OWNER and app_role not in COMPATIBLE_WORK_ROLES[target.global_role]:
            raise BusinessRuleError(
                f"Vai trò này không phù hợp với tài khoản {target.get_global_role_display()}.", field="app_role"
            )
        existing = ApplicationMember.objects.filter(application=app, user=target)
        if existing.filter(app_role=app_role).exists():
            raise BusinessRuleError("Tài khoản đã có vai trò này trên application.", field="email")
        if app_role != AppRole.OWNER and existing.exclude(app_role=AppRole.OWNER).exists():
            raise BusinessRuleError(
                "Tài khoản đã có một vai trò nghiệp vụ trên application. Đổi vai trò thay vì thêm mới.",
                field="email",
            )
        member = ApplicationMember.objects.create(application=app, user=target, app_role=app_role, assigned_by=actor)
        record(actor, "membership.grant", app, request=request,
               details={"user": target.username, "role": app_role})
    return member


def _check_member_right(actor, app, member, new_role=None):
    """Admin: any work role, archived applications included (admin area). Lead: developers only (DEC-33)."""
    if actor.is_active and actor.is_admin:
        return
    if not AppAccess(actor, app).can_manage_developer(member):
        raise PermissionDenied
    if new_role is not None and new_role not in DEVELOPER_ROLES:
        raise PermissionDenied


def _lock_member(actor, member_id):
    """Lock actor, member's user, application, then the membership row (DEC-08 order)."""
    actor = User.objects.select_for_update().get(pk=actor.pk)
    member = ApplicationMember.objects.get(pk=member_id)
    user, app = _lock_user_and_app(member.user_id, member.application_id)
    member = ApplicationMember.objects.select_for_update().get(pk=member_id)
    return actor, user, app, member


def change_membership(actor, member_id, new_role, request=None):
    """Swap a work role (e.g. viewer ↔ maintainer). Owner rows are revoked/added instead."""
    with transaction.atomic():
        actor, user, app, member = _lock_member(actor, member_id)
        _check_member_right(actor, app, member, new_role)
        if member.app_role == AppRole.OWNER or new_role == AppRole.OWNER:
            raise BusinessRuleError("Owner được thêm hoặc thu hồi riêng.", field="app_role")
        if new_role not in COMPATIBLE_WORK_ROLES[user.global_role]:
            raise BusinessRuleError("Vai trò không phù hợp với vai trò toàn cục của tài khoản.", field="app_role")
        old_role = member.app_role
        if old_role == new_role:
            return member, 0
        member.app_role = new_role
        member.save(update_fields=["app_role"])
        dropped = 0
        if old_role == AppRole.DEV_MAINTAINER:
            dropped = unassign_open(user, application_id=app.pk)
        record(actor, "membership.change", app, request=request,
               details={"user": user.username, "from": old_role, "to": new_role, "unassigned": dropped})
    return member, dropped


def revoke_membership(actor, member_id, request=None):
    with transaction.atomic():
        actor, user, app, member = _lock_member(actor, member_id)
        _check_member_right(actor, app, member)
        role = member.app_role
        member.delete()
        dropped = 0
        if role == AppRole.DEV_MAINTAINER:
            dropped = unassign_open(user, application_id=app.pk)
        record(actor, "membership.revoke", app, request=request,
               details={"user": user.username, "role": role, "unassigned": dropped})
    return dropped


def revoke_impact(member):
    from apps.findings.models import CLOSED_STATUSES, Vulnerability

    if member.app_role != AppRole.DEV_MAINTAINER:
        return 0
    return (
        Vulnerability.objects.filter(application_id=member.application_id, assigned_to_id=member.user_id)
        .exclude(status__in=CLOSED_STATUSES)
        .count()
    )
