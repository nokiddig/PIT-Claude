from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.models import GlobalRole, User
from apps.audit.services import record
from apps.core.http import admin_required, paginate
from apps.core.permissions import visible_vulnerabilities

from .filters import SORTS, VulnerabilityFilter
from .forms import TagForm
from .models import Tag


@admin_required
def vulnerability_list(request):
    vfilter = VulnerabilityFilter(request.GET, request.user, visible_vulnerabilities(request.user), admin_mode=True)
    page = paginate(request, vfilter.queryset.prefetch_related("tags"))
    return render(request, "vtadmin/vulnerabilities/list.html", {
        "vfilter": vfilter, "page": page, "sorts": SORTS, "section": "vulnerabilities",
        "assignees": User.objects.filter(global_role=GlobalRole.DEVELOPER).order_by("full_name"),
    })


@admin_required
@require_http_methods(["GET", "POST"])
def tag_list(request):
    form = TagForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        tag = form.save()
        messages.success(request, f"Đã tạo tag {tag.name}.")
        return redirect("vtadmin:tags")
    tags = Tag.objects.annotate(usage=Count("vulnerabilities"))
    return render(request, "vtadmin/tags/list.html", {"tags": tags, "form": form, "section": "tags"})


@admin_required
@require_http_methods(["GET", "POST"])
def tag_edit(request, pk):
    tag = get_object_or_404(Tag, pk=pk)
    form = TagForm(request.POST or None, instance=tag)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
            record(request.user, "tag.update", tag, request=request)
        messages.success(request, "Đã lưu tag.")
        return redirect("vtadmin:tags")
    return render(request, "vtadmin/tags/form.html", {"form": form, "tag": tag, "section": "tags",
                                                      "usage": tag.vulnerabilities.count()})


@admin_required
@require_POST
def tag_delete(request, pk):
    tag = get_object_or_404(Tag, pk=pk)
    with transaction.atomic():
        record(request.user, "tag.delete", tag, request=request, details={"usage": tag.vulnerabilities.count()})
        tag.delete()
    messages.success(request, f"Đã xóa tag {tag.name} khỏi danh mục và các báo cáo.")
    return redirect("vtadmin:tags")
