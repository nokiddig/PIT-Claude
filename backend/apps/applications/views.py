from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.exceptions import BusinessRuleError
from apps.core.http import login_required, paginate, safe_next
from apps.core.permissions import (
    AppAccess,
    accesses_for,
    get_application_or_404,
    visible_applications,
    visible_engagements,
    visible_vulnerabilities,
)
from apps.findings.filters import VulnerabilityFilter

from . import services
from .forms import ApplicationForm, MemberAddForm, MemberChangeForm
from .models import ApplicationMember, AppRole

OPEN = ["new", "in_progress", "in_review"]


@login_required
def application_list(request):
    qs = visible_applications(request.user).annotate(
        open_count=Count("vulnerabilities", filter=Q(vulnerabilities__status__in=OPEN)),
        engagement_count=Count("engagements", filter=Q(engagements__status="active"), distinct=True),
    )
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(app_code__icontains=q) | Q(name__icontains=q) | Q(owner_team__icontains=q))
    page = paginate(request, qs.order_by("app_code", "id"))
    access = accesses_for(request.user, page.object_list)
    return render(request, "applications/list.html", {"page": page, "q": q, "access": access})


@login_required
def application_detail(request, pk):
    app = get_application_or_404(request.user, pk)
    access = AppAccess(request.user, app)
    vfilter = VulnerabilityFilter(request.GET, request.user,
                                  visible_vulnerabilities(request.user).filter(application=app))
    members = ApplicationMember.objects.filter(application=app).select_related("user").order_by("user__full_name")
    owners = [m.user for m in members if m.app_role == AppRole.OWNER]
    team = [m for m in members if m.app_role != AppRole.OWNER]
    if not access.is_internal:  # developers see contacts and fellow developers, not the full roster
        team = [m for m in team if m.user.is_active and m.app_role in (AppRole.DEV_MAINTAINER, AppRole.DEV_VIEWER)]
    for m in team:
        m.manageable = access.can_manage_developer(m)
        m.revoke_impact = services.revoke_impact(m) if m.manageable else 0
    return render(request, "applications/detail.html", {
        "app": app,
        "access": access,
        "vfilter": vfilter,
        "page": paginate(request, vfilter.queryset),
        "engagements": visible_engagements(request.user).filter(application=app).annotate(
            vuln_count=Count("vulnerabilities")),
        "owners": owners,
        "team": team,
        "member_form": MemberAddForm(is_admin=request.user.is_admin) if access.can_add_developer else None,
        # Short labels: the row's chip already says "Developer", and the sidebar is narrow.
        "developer_roles": [(AppRole.DEV_MAINTAINER, "Maintainer"), (AppRole.DEV_VIEWER, "Viewer")],
    })


@login_required
@require_http_methods(["GET", "POST"])
def application_edit(request, pk):
    """Edit name, description, team and criticality from the workspace (DEC-32)."""
    app = get_application_or_404(request.user, pk)
    if not AppAccess(request.user, app).can_edit_application:
        raise PermissionDenied
    form = ApplicationForm(request.POST or None, instance=app)
    if request.method == "POST" and form.is_valid():
        services.update_application(request.user, app, form.cleaned_data, request=request)
        messages.success(request, "Đã lưu thông tin application.")
        return redirect("applications:detail", pk=app.pk)
    return render(request, "applications/edit.html", {"form": form, "app": app})


@login_required
@require_POST
def member_add(request, pk):
    app = get_application_or_404(request.user, pk)
    access = AppAccess(request.user, app)
    if not access.can_add_developer:
        raise PermissionDenied
    form = MemberAddForm(request.POST, is_admin=request.user.is_admin)
    if form.is_valid():
        try:
            member = services.grant_membership(request.user, app.pk, request=request, **form.cleaned_data)
        except BusinessRuleError as exc:
            messages.error(request, exc.message)
        else:
            messages.success(request, f"Đã thêm {member.user.full_name} với vai trò {member.get_app_role_display()}.")
    else:
        messages.error(request, "Nhập email hợp lệ và chọn vai trò.")
    return redirect(safe_next(request, app_url(app)))


def _developer_membership(request, pk, member_id):
    """404 outside scope or for another application's row; 403 when the user may not manage it (DEC-33)."""
    app = get_application_or_404(request.user, pk)
    member = ApplicationMember.objects.filter(pk=member_id, application=app).select_related("user").first()
    if member is None:
        raise Http404
    if not AppAccess(request.user, app).can_manage_developer(member):
        raise PermissionDenied
    return app, member


@login_required
@require_POST
def member_change(request, pk, member_id):
    app, member = _developer_membership(request, pk, member_id)
    form = MemberChangeForm(request.POST, developer_only=True)
    if not form.is_valid():
        messages.error(request, "Chọn Maintainer hoặc Viewer.")
        return redirect(app_url(app))
    try:
        member, dropped = services.change_membership(request.user, member.pk, form.cleaned_data["app_role"],
                                                     request=request)
    except BusinessRuleError as exc:
        messages.error(request, exc.message)
    else:
        extra = f" Đã bỏ {dropped} phân công chưa đóng." if dropped else ""
        messages.success(request, f"{member.user.full_name} giờ là {member.get_app_role_display()}.{extra}")
    return redirect(app_url(app))


@login_required
@require_POST
def member_revoke(request, pk, member_id):
    app, member = _developer_membership(request, pk, member_id)
    dropped = services.revoke_membership(request.user, member.pk, request=request)
    extra = f" Đã bỏ {dropped} phân công chưa đóng." if dropped else ""
    messages.success(request, f"Đã thu hồi quyền của {member.user.full_name} trên {app.app_code}.{extra}")
    return redirect(app_url(app))


def app_url(app):
    from django.urls import reverse

    return reverse("applications:detail", args=[app.pk]) + "#members"
