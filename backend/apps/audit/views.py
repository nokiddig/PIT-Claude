from django.db.models import Q
from django.shortcuts import render

from apps.core.http import admin_required, paginate

from .models import AuditEvent
from .services import ACTION_LABELS


@admin_required
def audit_list(request):
    qs = AuditEvent.objects.select_related("actor")
    action = request.GET.get("action")
    if action in ACTION_LABELS:
        qs = qs.filter(action=action)
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(object_label__icontains=q) | Q(actor__username__icontains=q))
    page = paginate(request, qs.order_by("-created_at", "id"), per_page=50)
    return render(request, "vtadmin/audit/list.html", {
        "page": page, "action": action or "", "q": q, "actions": sorted(ACTION_LABELS.items(), key=lambda x: x[1]),
        "labels": ACTION_LABELS, "is_filtered": bool(action or q), "section": "audit",
    })
