from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.core.exceptions import BusinessRuleError
from apps.core.http import login_required, wants_json
from apps.core.permissions import get_vulnerability_or_404

from . import services
from .models import Attachment, AttachmentSection


@login_required
@require_POST
def upload(request, pk):
    """Evidence upload (form) or inline image upload (fetch → JSON with a Markdown snippet)."""
    vuln = get_vulnerability_or_404(request.user, pk)
    inline = request.POST.get("inline") == "1"
    try:
        attachment = services.upload(
            request.user, vuln.pk, request.FILES.get("file"),
            section=request.POST.get("section", AttachmentSection.POC), inline=inline, request=request,
        )
    except BusinessRuleError as exc:
        if wants_json(request):
            return JsonResponse({"error": exc.message}, status=422)
        messages.error(request, exc.message)
        return redirect(reverse("findings:detail", args=[vuln.pk]) + "#evidence")
    except PermissionDenied:
        if wants_json(request):
            return JsonResponse({"error": "Bạn không có quyền tải tệp lên báo cáo này."}, status=403)
        raise
    if wants_json(request):
        alt = attachment.file_name.rsplit(".", 1)[0][:80]
        return JsonResponse({
            "id": str(attachment.id), "url": attachment.content_url,
            "markdown": f"![{alt}]({attachment.content_url})",
        }, status=201)
    messages.success(request, f"Đã tải lên {attachment.file_name}.")
    return redirect(reverse("findings:detail", args=[vuln.pk]) + "#evidence")


@login_required
@require_GET
def content(request, pk):
    """Serve a file only after re-checking read access to the parent report (AC-12)."""
    attachment = Attachment.objects.filter(pk=pk, deleted_at__isnull=True).first()
    if attachment is None:
        raise Http404
    get_vulnerability_or_404(request.user, attachment.vulnerability_id)
    try:
        handle = attachment.file.open("rb")
    except FileNotFoundError:
        raise Http404
    response = FileResponse(handle, content_type=attachment.mime_type,
                            as_attachment=not attachment.is_image, filename=attachment.file_name)
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; sandbox"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


@login_required
@require_POST
def delete(request, pk):
    attachment = Attachment.objects.filter(pk=pk).first()
    if attachment is None:
        raise Http404
    vuln = get_vulnerability_or_404(request.user, attachment.vulnerability_id)
    try:
        services.soft_delete(request.user, pk, request=request)
    except BusinessRuleError as exc:
        messages.error(request, exc.message)
    else:
        messages.success(request, f"Đã gỡ {attachment.file_name}.")
    anchor = "" if attachment.is_inline else "#evidence"
    target = "findings:edit" if attachment.is_inline else "findings:detail"
    return redirect(reverse(target, args=[vuln.pk]) + anchor)
