from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.exceptions import BusinessRuleError
from apps.core.http import admin_required, paginate, safe_next

from . import services
from .forms import ApplicationForm, MemberAddForm, MemberChangeForm
from .models import Application, ApplicationMember, Criticality, RecordStatus


@admin_required
def app_list(request):
    qs = Application.objects.annotate(
        member_count=Count("members", distinct=True),
        vuln_count=Count("vulnerabilities", distinct=True),
    )
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(app_code__icontains=q) | Q(name__icontains=q))
    team = (request.GET.get("team") or "").strip()
    if team:
        qs = qs.filter(owner_team__icontains=team)
    crit = request.GET.get("criticality")
    if crit in Criticality.values:
        qs = qs.filter(criticality=crit)
    status = request.GET.get("status")
    if status in RecordStatus.values:
        qs = qs.filter(status=status)
    page = paginate(request, qs.order_by("app_code", "id"))
    return render(request, "vtadmin/applications/list.html", {
        "page": page, "q": q, "team": team, "criticality": crit or "", "status": status or "",
        "criticalities": Criticality.choices, "statuses": RecordStatus.choices,
        "is_filtered": bool(q or team or crit or status), "section": "applications",
    })


@admin_required
@require_http_methods(["GET", "POST"])
def app_create(request):
    form = ApplicationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            app = services.create_application(request.user, form.cleaned_data, request=request)
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
        else:
            messages.success(request, f"Đã tạo application {app.app_code}.")
            return redirect("vtadmin:app_members", pk=app.pk)
    return render(request, "vtadmin/applications/form.html", {"form": form, "section": "applications"})


@admin_required
@require_http_methods(["GET", "POST"])
def app_edit(request, pk):
    app = get_object_or_404(Application, pk=pk)
    form = ApplicationForm(request.POST or None, instance=app)
    if request.method == "POST" and form.is_valid():
        services.update_application(request.user, app, form.cleaned_data, request=request)
        messages.success(request, "Đã lưu application.")
        return redirect("vtadmin:applications")
    return render(request, "vtadmin/applications/form.html", {"form": form, "app": app, "section": "applications"})


@admin_required
@require_POST
def app_set_status(request, pk, status):
    app = get_object_or_404(Application, pk=pk)
    services.set_application_status(request.user, app, status, request=request)
    verb = "Đã lưu trữ" if status == RecordStatus.ARCHIVED else "Đã khôi phục"
    messages.success(request, f"{verb} {app.app_code}.")
    return redirect(safe_next(request, "vtadmin:applications"))


@admin_required
def app_members(request, pk):
    app = get_object_or_404(Application, pk=pk)
    members = list(ApplicationMember.objects.filter(application=app).select_related("user", "assigned_by")
                   .order_by("user__full_name", "app_role"))
    for m in members:
        m.revoke_impact = services.revoke_impact(m)
    return render(request, "vtadmin/applications/members.html", {
        "app": app, "members": members, "add_form": MemberAddForm(is_admin=True),
        "change_form": MemberChangeForm(), "section": "applications",
    })


@admin_required
@require_POST
def app_member_add(request, pk):
    app = get_object_or_404(Application, pk=pk)
    form = MemberAddForm(request.POST, is_admin=True)
    if form.is_valid():
        try:
            m = services.grant_membership(request.user, app.pk, request=request, **form.cleaned_data)
            messages.success(request, f"Đã cấp {m.get_app_role_display()} cho {m.user.full_name}.")
        except BusinessRuleError as exc:
            messages.error(request, exc.message)
    else:
        messages.error(request, "Nhập email hợp lệ và chọn vai trò.")
    return redirect("vtadmin:app_members", pk=pk)


@admin_required
@require_POST
def app_member_change(request, pk, member_id):
    form = MemberChangeForm(request.POST)
    if form.is_valid():
        try:
            m, dropped = services.change_membership(request.user, member_id, form.cleaned_data["app_role"],
                                                    request=request)
            extra = f" Đã bỏ {dropped} phân công chưa đóng." if dropped else ""
            messages.success(request, f"Đã đổi vai trò của {m.user.full_name}.{extra}")
        except BusinessRuleError as exc:
            messages.error(request, exc.message)
    return redirect("vtadmin:app_members", pk=pk)


@admin_required
@require_POST
def app_member_revoke(request, pk, member_id):
    get_object_or_404(ApplicationMember, pk=member_id, application_id=pk)
    dropped = services.revoke_membership(request.user, member_id, request=request)
    extra = f" Đã bỏ {dropped} phân công chưa đóng." if dropped else ""
    messages.success(request, f"Đã thu hồi quyền.{extra}")
    return redirect("vtadmin:app_members", pk=pk)
