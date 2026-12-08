from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.applications.models import Application, RecordStatus
from apps.core.exceptions import BusinessRuleError
from apps.core.http import admin_required, paginate, safe_next
from apps.findings.filters import _uuid

from . import services
from .forms import EngagementForm
from .models import Engagement

SORTS = {"start": ("-start_date", "id"), "created": ("-created_at", "id")}


@admin_required
def engagement_list(request):
    qs = Engagement.objects.select_related("application").annotate(vuln_count=Count("vulnerabilities"))
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(application__app_code__icontains=q))
    app = _uuid(request.GET.get("application"))
    if app:
        qs = qs.filter(application_id=app)
    status = request.GET.get("status")
    if status in RecordStatus.values:
        qs = qs.filter(status=status)
    sort = request.GET.get("sort") if request.GET.get("sort") in SORTS else "start"
    page = paginate(request, qs.order_by(*SORTS[sort]))
    return render(request, "vtadmin/engagements/list.html", {
        "page": page, "q": q, "application": app or "", "status": status or "", "sort": sort,
        "applications": Application.objects.order_by("app_code"), "statuses": RecordStatus.choices,
        "is_filtered": bool(q or app or status), "section": "engagements",
    })


@admin_required
@require_http_methods(["GET", "POST"])
def engagement_edit(request, pk):
    """Admin can edit archived engagements too; the application stays read-only."""
    engagement = get_object_or_404(Engagement.objects.select_related("application"), pk=pk)
    form = EngagementForm(request.POST or None, instance=engagement)
    if request.method == "POST" and form.is_valid():
        try:
            services.update_engagement(request.user, engagement.pk, form.cleaned_data, request=request)
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
        else:
            messages.success(request, "Đã lưu engagement.")
            return redirect(safe_next(request, "vtadmin:engagements"))
    return render(request, "vtadmin/engagements/form.html", {
        "form": form, "engagement": engagement, "section": "engagements",
    })


@admin_required
@require_POST
def engagement_set_status(request, pk, status):
    engagement = services.set_engagement_status(request.user, pk, status, request=request)
    verb = "Đã lưu trữ" if status == RecordStatus.ARCHIVED else "Đã khôi phục"
    note = ""
    if status == RecordStatus.ACTIVE and engagement.application.status != RecordStatus.ACTIVE:
        note = " Engagement chỉ hiển thị lại khi application cha được khôi phục."
    messages.success(request, f"{verb} {engagement.name}.{note}")
    return redirect(safe_next(request, "vtadmin:engagements"))
