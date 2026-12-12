from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods, require_POST

from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError
from apps.core.http import login_required, paginate
from apps.core.permissions import (
    AppAccess,
    get_application_or_404,
    get_engagement_or_404,
    manageable_applications,
    visible_engagements,
    visible_vulnerabilities,
)
from apps.findings.exports import build_engagement_workbook
from apps.findings.filters import VulnerabilityFilter

from . import services
from .forms import EngagementForm

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@login_required
def engagement_list(request):
    qs = visible_engagements(request.user).annotate(vuln_count=Count("vulnerabilities"))
    page = paginate(request, qs.order_by("-start_date", "-created_at", "id"))
    return render(request, "engagements/list.html", {
        "page": page, "can_create": manageable_applications(request.user).exists(),
    })


@login_required
def engagement_detail(request, pk):
    engagement = get_engagement_or_404(request.user, pk)
    access = AppAccess(request.user, engagement.application)
    base = visible_vulnerabilities(request.user).filter(engagement=engagement)
    vfilter = VulnerabilityFilter(request.GET, request.user, base)
    return render(request, "engagements/detail.html", {
        "engagement": engagement, "access": access, "vfilter": vfilter,
        "page": paginate(request, vfilter.queryset), "total": base.count(),
    })


def _save(request, form, *, application_id=None, engagement=None):
    data = form.cleaned_data
    try:
        if engagement is None:
            return services.create_engagement(request.user, application_id, data, request=request)
        return services.update_engagement(request.user, engagement.pk, data, request=request)
    except BusinessRuleError as exc:
        form.add_error(exc.field, exc.message)
        return None


@login_required
@require_http_methods(["GET", "POST"])
def engagement_create(request, app_pk=None):
    """Create from an application page (application fixed) or from /engagements/ (pick one)."""
    app = None
    if app_pk:
        app = get_application_or_404(request.user, app_pk)
        if not AppAccess(request.user, app).can_manage_engagements:
            raise PermissionDenied
        form = EngagementForm(request.POST or None)
    else:
        apps = manageable_applications(request.user)
        if not apps.exists():
            raise PermissionDenied
        form = EngagementForm(request.POST or None, applications=apps,
                              initial={"application": request.GET.get("application")})
    if request.method == "GET":
        form.initial.setdefault("start_date", timezone.localdate())
    if request.method == "POST" and form.is_valid():
        app_id = app.pk if app else form.cleaned_data["application"].pk
        engagement = _save(request, form, application_id=app_id)
        if engagement:
            messages.success(request, f"Đã tạo engagement {engagement.name}.")
            return redirect("engagements:detail", pk=engagement.pk)
    return render(request, "engagements/form.html", {"form": form, "app": app, "creating": True})


@login_required
@require_http_methods(["GET", "POST"])
def engagement_edit(request, pk):
    engagement = get_engagement_or_404(request.user, pk)
    if not AppAccess(request.user, engagement.application).can_manage_engagements:
        raise PermissionDenied
    form = EngagementForm(request.POST or None, instance=engagement)
    if request.method == "POST" and form.is_valid():
        if _save(request, form, engagement=engagement):
            messages.success(request, "Đã lưu engagement.")
            return redirect("engagements:detail", pk=engagement.pk)
    return render(request, "engagements/form.html", {
        "form": form, "engagement": engagement, "app": engagement.application, "creating": False,
    })


@login_required
@require_POST
def engagement_export(request, pk):
    """Excel with every published report of the engagement, closed included, drafts excluded (DEC-23, AC-16)."""
    engagement = get_engagement_or_404(request.user, pk)
    if not AppAccess(request.user, engagement.application).can_export:
        raise PermissionDenied
    content = build_engagement_workbook(engagement)
    record(request.user, "engagement.export", engagement, request=request)
    stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
    name = f"{engagement.application.app_code}-{slugify(engagement.name) or 'engagement'}-{stamp}.xlsx"
    response = HttpResponse(content, content_type=XLSX)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response
