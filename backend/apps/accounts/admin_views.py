from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.exceptions import BusinessRuleError
from apps.core.http import admin_required, paginate

from . import services
from .forms import AdminUserCreateForm, AdminUserEditForm, UserStatusForm
from .models import GlobalRole, User


@admin_required
def user_list(request):
    qs = User.objects.all()
    q = (request.GET.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(full_name__icontains=q))
    role = request.GET.get("role")
    if role in GlobalRole.values:
        qs = qs.filter(global_role=role)
    state = request.GET.get("state")
    if state == "active":
        qs = qs.filter(is_active=True)
    elif state == "inactive":
        qs = qs.filter(is_active=False)
    elif state == "unverified":
        qs = qs.filter(email_verified_at__isnull=True)
    page = paginate(request, qs.order_by("full_name", "id"))
    return render(request, "vtadmin/users/list.html", {
        "page": page, "q": q, "role": role or "", "state": state or "", "roles": GlobalRole.choices,
        "is_filtered": bool(q or role or state), "section": "users",
    })


@admin_required
@require_http_methods(["GET", "POST"])
def user_create(request):
    form = AdminUserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            user, sent = services.create_user(request.user, request=request, **form.service_kwargs())
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
        else:
            if sent is None:
                messages.success(request, f"Đã tạo {user.username}. Tài khoản đăng nhập được ngay bằng mật khẩu "
                                          "bạn vừa đặt; hãy báo mật khẩu cho người dùng qua kênh riêng.")
            elif sent:
                messages.success(request, f"Đã tạo {user.username} và gửi lời mời đặt mật khẩu tới {user.email}.")
            else:
                messages.warning(request, f"Đã tạo {user.username} nhưng chưa gửi được email mời. "
                                          "Dùng nút Gửi lại lời mời khi SMTP hoạt động.")
            return redirect("vtadmin:user_edit", pk=user.pk)
    return render(request, "vtadmin/users/form.html", {"form": form, "section": "users", "creating": True})


@admin_required
@require_http_methods(["GET", "POST"])
def user_edit(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = AdminUserEditForm(target, request.POST or None, initial={
        "full_name": target.full_name, "email": target.pending_email or target.email,
        "global_role": target.global_role,
    })
    impact = services.impact_summary(target)
    if request.method == "POST" and form.is_valid():
        try:
            user, pending = services.update_user(request.user, target.pk, request=request, **form.cleaned_data)
        except BusinessRuleError as exc:
            form.add_error(exc.field, exc.message)
        else:
            messages.success(request, "Đã lưu tài khoản.")
            if pending:
                messages.info(request, f"Đã gửi liên kết xác minh tới {user.pending_email}.")
            return redirect("vtadmin:user_edit", pk=target.pk)
    return render(request, "vtadmin/users/form.html", {
        "form": form, "target": target, "impact": impact, "section": "users", "creating": False,
    })


@admin_required
@require_http_methods(["GET", "POST"])
def user_status(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = UserStatusForm(request.POST or None, initial={"is_active": "1" if target.is_active else "0"})
    impact = services.impact_summary(target)
    if request.method == "POST" and form.is_valid():
        try:
            _, dropped = services.set_active(request.user, target.pk, form.cleaned_data["is_active"], request=request)
        except BusinessRuleError as exc:
            form.add_error(None, exc.message)
        else:
            state = "kích hoạt lại" if form.cleaned_data["is_active"] else "vô hiệu hóa"
            extra = f" Đã bỏ {dropped} phân công chưa đóng." if dropped else ""
            messages.success(request, f"Đã {state} {target.username}.{extra}")
            return redirect("vtadmin:users")
    return render(request, "vtadmin/users/status.html", {
        "form": form, "target": target, "impact": impact, "section": "users",
    })


@admin_required
@require_POST
def user_invite(request, pk):
    target = get_object_or_404(User, pk=pk)
    if services.resend_invitation(request.user, target, request=request):
        messages.success(request, f"Đã gửi liên kết đặt mật khẩu tới {target.email}.")
    else:
        messages.error(request, "Không gửi được email. Kiểm tra cấu hình SMTP.")
    return redirect("vtadmin:user_edit", pk=pk)
