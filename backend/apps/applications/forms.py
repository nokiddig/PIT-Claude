from django import forms

from .models import Application, AppRole, Criticality


class ApplicationForm(forms.ModelForm):
    class Meta:
        model = Application
        fields = ["app_code", "name", "description", "owner_team", "criticality"]
        labels = {
            "app_code": "Mã application", "name": "Tên", "description": "Mô tả",
            "owner_team": "Đội phụ trách", "criticality": "Mức quan trọng",
        }
        help_texts = {"app_code": "2–20 ký tự: chữ, số, gạch dưới hoặc gạch ngang; chữ thường tự chuyển thành in hoa. "
                                  "Dùng làm tiền tố mã báo cáo (VD: PAY → PAY-001), không đổi được sau khi tạo."}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["criticality"].choices = Criticality.choices
        if not self.creating:
            self.fields["app_code"].disabled = True  # DEC-12: the code is already the prefix of report codes

    @property
    def creating(self):
        # Not `instance.pk`: the UUID default gives an unsaved Application a pk too.
        return self.instance._state.adding

    def clean_app_code(self):
        code = (self.cleaned_data.get("app_code") or "").strip().upper()
        if self.creating and Application.objects.filter(app_code__iexact=code).exists():
            raise forms.ValidationError("Mã application đã tồn tại.")
        return code


ROLE_CHOICES_ADMIN = [
    (AppRole.OWNER, "Đầu mối (owner)"),
    (AppRole.LEAD, "Lead"),
    (AppRole.PENTESTER, "Pentester"),
    (AppRole.DEV_MAINTAINER, "Developer · Maintainer"),
    (AppRole.DEV_VIEWER, "Developer · Viewer"),
]
ROLE_CHOICES_LEAD = [
    (AppRole.DEV_MAINTAINER, "Developer · Maintainer"),
    (AppRole.DEV_VIEWER, "Developer · Viewer"),
]


class MemberAddForm(forms.Form):
    email = forms.EmailField(label="Email tài khoản", max_length=254,
                             help_text="Nhập đầy đủ email đã đăng ký và đã xác minh.")
    app_role = forms.ChoiceField(label="Vai trò trên application")

    def __init__(self, *args, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["app_role"].choices = ROLE_CHOICES_ADMIN if is_admin else ROLE_CHOICES_LEAD
        self.fields["app_role"].initial = AppRole.DEV_VIEWER


class MemberChangeForm(forms.Form):
    app_role = forms.ChoiceField(label="Vai trò mới", choices=ROLE_CHOICES_ADMIN[1:])

    def __init__(self, *args, developer_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        if developer_only:  # workspace page: Maintainer ↔ Viewer only (DEC-33)
            self.fields["app_role"].choices = ROLE_CHOICES_LEAD
