from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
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
from .forms import ApplicationForm, MemberAddForm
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


def app_url(app):
    from django.urls import reverse

    return reverse("applications:detail", args=[app.pk]) + "#members"
