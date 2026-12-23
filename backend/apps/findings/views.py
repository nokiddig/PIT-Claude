from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.http import require_http_methods, require_POST

from apps.applications.models import ApplicationMember, AppRole, RecordStatus
from apps.attachments.models import AttachmentSection
from apps.audit.services import record
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.http import login_required, paginate
from apps.core.permissions import (
    AppAccess,
    assignment_candidates,
    can_export_vulnerability_list,
    creatable_engagements,
    exportable_vulnerabilities,
    get_engagement_or_404,
    get_vulnerability_or_404,
    visible_vulnerabilities,
)
from apps.engagements.models import Engagement

from . import services
from .exports import build_list_workbook
from .filters import SORTS, VulnerabilityFilter, _uuid
from .forms import AssignForm, CommentForm, StatusForm, UploadForm, VulnCreateForm, VulnEditForm
from .models import CLOSED_STATUSES, SLA_DAYS, STATUS_ORDER, VulnComment, VulnStatus

DIALOG_HEADER = "X-Vulntrack-Dialog"
HISTORY_VISIBLE = 5  # status history entries shown before the rest fold away


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@login_required
def vulnerability_list(request):
    vfilter = VulnerabilityFilter(request.GET, request.user, visible_vulnerabilities(request.user))
    export_url = None
    # Drafts never go into a file, so a draft-only filter offers no export.
    if can_export_vulnerability_list(request.user) and vfilter.status != VulnStatus.DRAFT:
        export_url = f"{reverse('findings:export')}?{urlencode(vfilter.params())}"
    return render(request, "findings/list.html", {
        "vfilter": vfilter, "page": paginate(request, vfilter.queryset), "sorts": SORTS,
        "can_create": creatable_engagements(request.user).exists(), "export_url": export_url,
    })


@login_required
@require_POST
def vulnerability_export(request):
    """Excel of the list as filtered and sorted on screen; published reports only (DEC-34, review D-12)."""
    if not can_export_vulnerability_list(request.user):
        raise PermissionDenied
    vfilter = VulnerabilityFilter(request.GET, request.user, exportable_vulnerabilities(request.user))
    content, rows = build_list_workbook(vfilter.queryset)
    record(request.user, "vulnerability.export", label="Danh sách Vulnerability", object_type="vulnerability",
           details={**vfilter.params(), "rows": rows}, request=request)
    stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
    response = HttpResponse(content, content_type=XLSX)
    response["Content-Disposition"] = f'attachment; filename="vulnerabilities-{stamp}.xlsx"'
    return response


# ---------------------------------------------------------------------------
# Create (dialog with JavaScript, full page without)
# ---------------------------------------------------------------------------

@login_required
@require_http_methods(["GET", "POST"])
def vulnerability_create(request, engagement_pk=None):
    engagements = creatable_engagements(request.user).order_by("application__app_code", "-start_date")
    fixed = None
    if engagement_pk is not None:
        fixed = get_engagement_or_404(request.user, engagement_pk)
        if not AppAccess(request.user, fixed.application).can_create_vulnerability:
            raise PermissionDenied
        engagements = engagements.filter(pk=fixed.pk)
    elif not engagements.exists():
        raise PermissionDenied
    else:
        # Opened from an application page: offer only that application's engagements when it has any.
        app_id = _uuid(request.GET.get("application"))
        scoped = engagements.filter(application_id=app_id) if app_id else engagements.none()
        if scoped.exists():
            engagements = scoped

    initial = {}
    if request.GET.get("engagement"):
        initial["engagement"] = request.GET["engagement"]
    form = VulnCreateForm(request.POST or None, engagements=engagements, fixed_engagement=fixed, initial=initial)
    is_dialog = request.headers.get(DIALOG_HEADER) == "1"

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            vuln = services.create_draft(
                request.user, engagement_id=data["engagement"].pk, title=data["title"],
                description=data["description"], severity=data["severity"],
                tag_ids=[t.pk for t in data["tags"]], new_tags=data["new_tags"],
            )
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
        else:
            location = reverse("findings:detail", args=[vuln.pk])
            if is_dialog:
                response = JsonResponse({"location": location, "code": vuln.vuln_code}, status=201)
                response["Location"] = location
                return response
            messages.success(request, f"Đã lưu bản nháp {vuln.vuln_code}.")
            return redirect(location)

    context = {"form": form, "fixed_engagement": fixed}
    if is_dialog:
        html = render_to_string("findings/_create_fields.html", context, request=request)
        return JsonResponse({"html": html}, status=422 if request.method == "POST" else 200)
    return render(request, "findings/create.html", context)


# ---------------------------------------------------------------------------
# Detail
# ---------------------------------------------------------------------------

def _contacts(vuln):
    """Reporter, owners and active developers of the application (access-control.md)."""
    members = (ApplicationMember.objects.filter(application_id=vuln.application_id)
               .select_related("user").order_by("user__full_name"))
    owners = [m.user for m in members if m.app_role == AppRole.OWNER]
    developers = [m.user for m in members
                  if m.app_role in (AppRole.DEV_MAINTAINER, AppRole.DEV_VIEWER) and m.user.is_active]
    return {"reporter": vuln.created_by, "owners": owners, "developers": developers}


def suggested_status(current, targets):
    """Pre-select the next lifecycle step; closed reports get no default so reopening is deliberate."""
    if current in CLOSED_STATUSES:
        return ""
    later = STATUS_ORDER[STATUS_ORDER.index(current) + 1:]
    return next((s for s in later if s in targets), "")


def _detail_context(request, vuln, *, status_form=None, assign_form=None, comment_form=None, upload_form=None):
    user = request.user
    access = AppAccess(user, vuln.application)
    if not access.can_view_vuln(vuln):
        raise Http404
    comments = vuln.comments.select_related("user")
    logs = vuln.status_logs.select_related("changed_by")
    if not access.is_internal:
        comments = comments.filter(is_internal=False)
        logs = logs.exclude(new_status=VulnStatus.DRAFT)  # review B-03
    logs = list(logs)
    # The history sits in the side column above the status form (DEC-29): the latest entries stay in view,
    # older ones fold away so a long history does not push the form down.
    older_logs, recent_logs = logs[:-HISTORY_VISIBLE], logs[-HISTORY_VISIBLE:]
    attachments = list(vuln.attachments.filter(deleted_at__isnull=True, is_inline=False)
                       .select_related("uploaded_by"))
    for attachment in attachments:
        attachment.can_delete = access.can_delete_attachment(vuln, attachment)
    groups = [(value, label, [a for a in attachments if a.section == value])
              for value, label in AttachmentSection.choices]
    has_retest = any(a.section == AttachmentSection.RETEST_EVIDENCE for a in attachments)
    has_files = bool(attachments)

    targets = access.status_targets(vuln)
    if status_form is None and targets:
        status_form = StatusForm(targets=targets, initial={"revision": vuln.revision,
                                                           "status": suggested_status(vuln.status, targets)})
    candidates = list(assignment_candidates(access)) if access.can_assign(vuln) else []
    if assign_form is None and access.can_assign(vuln):
        suggested = None
        if vuln.due_date:
            suggested = timezone.localtime(vuln.due_date).date()
        elif vuln.status != VulnStatus.DRAFT:
            suggested = timezone.localdate() + timezone.timedelta(days=SLA_DAYS[vuln.severity])
        assign_form = AssignForm(candidates=candidates, initial={
            "revision": vuln.revision, "assignee": str(vuln.assigned_to_id or ""), "due_date": suggested,
        })
    if comment_form is None:
        comment_form = CommentForm(initial={"is_internal": vuln.status == VulnStatus.DRAFT})
    if upload_form is None and access.can_upload(vuln):
        upload_form = UploadForm()
    engagement_link = vuln.engagement if vuln.engagement and vuln.engagement.status == RecordStatus.ACTIVE else None
    return {
        "vuln": vuln, "access": access, "comments": comments, "logs": logs, "groups": groups,
        "recent_logs": recent_logs, "older_logs": older_logs,
        "has_retest": has_retest, "has_files": has_files, "status_form": status_form, "assign_form": assign_form,
        "comment_form": comment_form, "upload_form": upload_form, "contacts": _contacts(vuln),
        "engagement_link": engagement_link, "tags": vuln.tags.all(),
        "sla_days": SLA_DAYS[vuln.severity], "can_edit": access.can_edit_vuln(vuln),
        "max_upload_mb": settings.ATTACHMENT_MAX_BYTES // (1024 * 1024),
    }


@login_required
def vulnerability_detail(request, pk):
    vuln = get_vulnerability_or_404(request.user, pk)
    return render(request, "findings/detail.html", _detail_context(request, vuln))


# ---------------------------------------------------------------------------
# Edit
# ---------------------------------------------------------------------------

def _edit_engagements(vuln):
    return Engagement.objects.filter(application_id=vuln.application_id).filter(
        Q(status=RecordStatus.ACTIVE) | Q(pk=vuln.engagement_id)
    ).order_by("-start_date")


@login_required
@require_http_methods(["GET", "POST"])
def vulnerability_edit(request, pk):
    vuln = get_vulnerability_or_404(request.user, pk)
    access = AppAccess(request.user, vuln.application)
    if not access.can_edit_vuln(vuln):
        raise PermissionDenied
    initial = {
        "revision": vuln.revision, "title": vuln.title, "engagement": vuln.engagement_id,
        "severity": vuln.severity, "cvss_score": vuln.cvss_score, "cvss_vector": vuln.cvss_vector,
        "affected_assets": "\n".join(vuln.affected_assets or []), "tags": vuln.tags.all(),
        **{f: getattr(vuln, f) for f in VulnEditForm.markdown_fields},
    }
    form = VulnEditForm(request.POST or None, engagements=_edit_engagements(vuln), initial=initial)
    status_code = 200
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        data["engagement_id"] = data.pop("engagement").pk
        try:
            services.update_report(request.user, vuln.pk, revision=data.pop("revision"), data=data,
                                   tag_ids=[t.pk for t in data.pop("tags")], new_tags=data.pop("new_tags"))
        except ConflictError as exc:
            form.add_error(None, exc.message)
            status_code = 409
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
        else:
            messages.success(request, "Đã lưu báo cáo.")
            return redirect("findings:detail", pk=vuln.pk)
    elif request.method == "POST":
        status_code = 422
    inline_images = vuln.attachments.filter(deleted_at__isnull=True, is_inline=True).order_by("-created_at")
    return render(request, "findings/edit.html", {
        "form": form, "vuln": vuln, "access": access, "inline_images": inline_images,
        "can_upload": access.can_upload(vuln),
    }, status=status_code)


# ---------------------------------------------------------------------------
# Status, assignment, comments
# ---------------------------------------------------------------------------

def _rerender(request, vuln, status, **forms):
    vuln = get_vulnerability_or_404(request.user, vuln.pk)
    return render(request, "findings/detail.html", _detail_context(request, vuln, **forms), status=status)


@login_required
@require_POST
def vulnerability_status(request, pk):
    vuln = get_vulnerability_or_404(request.user, pk)
    access = AppAccess(request.user, vuln.application)
    targets = access.status_targets(vuln)
    if not targets:
        raise PermissionDenied
    form = StatusForm(request.POST, targets=targets)
    if not form.is_valid():
        return _rerender(request, vuln, 422, status_form=form)
    data = form.cleaned_data
    try:
        vuln = services.change_status(request.user, vuln.pk, new_status=data["status"], revision=data["revision"],
                                      note=data["note"])
    except ConflictError as exc:
        messages.error(request, exc.message)
        return _rerender(request, vuln, 409)
    except BusinessRuleError as exc:
        form.add_error(exc.field if exc.field in form.fields else None, exc.message)
        return _rerender(request, vuln, 422, status_form=form)
    messages.success(request, f"Đã chuyển {vuln.vuln_code} sang {vuln.get_status_display()}.")
    return redirect("findings:detail", pk=vuln.pk)


@login_required
@require_POST
def vulnerability_assign(request, pk):
    vuln = get_vulnerability_or_404(request.user, pk)
    access = AppAccess(request.user, vuln.application)
    if not access.can_assign(vuln):
        raise PermissionDenied
    form = AssignForm(request.POST, candidates=assignment_candidates(access))
    if not form.is_valid():
        return _rerender(request, vuln, 422, assign_form=form)
    data = form.cleaned_data
    try:
        vuln = services.assign(request.user, vuln.pk, assignee_id=data["assignee"] or None,
                               due_day=data["due_date"], revision=data["revision"], request=request)
    except ConflictError as exc:
        messages.error(request, exc.message)
        return _rerender(request, vuln, 409)
    except BusinessRuleError as exc:
        form.add_error("assignee", exc.message)
        return _rerender(request, vuln, 422, assign_form=form)
    if vuln.assigned_to:
        messages.success(request, f"Đã giao {vuln.vuln_code} cho {vuln.assigned_to.full_name}.")
    else:
        messages.success(request, f"Đã bỏ phân công {vuln.vuln_code}.")
    return redirect("findings:detail", pk=vuln.pk)


@login_required
@require_POST
def comment_add(request, pk):
    vuln = get_vulnerability_or_404(request.user, pk)
    form = CommentForm(request.POST)
    if not form.is_valid():
        return _rerender(request, vuln, 422, comment_form=form)
    try:
        services.add_comment(request.user, vuln.pk, content=form.cleaned_data["content"],
                             is_internal=form.cleaned_data["is_internal"])
    except BusinessRuleError as exc:
        form.add_error("content", exc.message)
        return _rerender(request, vuln, 422, comment_form=form)
    return redirect(reverse("findings:detail", args=[vuln.pk]) + "#comments")


@login_required
@require_http_methods(["GET", "POST"])
def comment_edit(request, pk):
    comment = VulnComment.objects.select_related("vulnerability").filter(pk=pk).first()
    if comment is None:
        raise Http404
    vuln = get_vulnerability_or_404(request.user, comment.vulnerability_id)
    access = AppAccess(request.user, vuln.application)
    if comment.is_internal and not access.is_internal:
        raise Http404
    if comment.user_id != request.user.pk:
        raise PermissionDenied
    form = CommentForm(request.POST or None, initial={"content": comment.content})
    if request.method == "POST" and form.is_valid():
        try:
            services.edit_comment(request.user, comment.pk, content=form.cleaned_data["content"])
        except BusinessRuleError as exc:
            form.add_error("content", exc.message)
        else:
            return redirect(reverse("findings:detail", args=[vuln.pk]) + f"#c-{comment.pk}")
    return render(request, "findings/comment_edit.html", {"form": form, "comment": comment, "vuln": vuln})
