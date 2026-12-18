import re
from decimal import Decimal

from django import forms

from apps.attachments.models import AttachmentSection

from .models import CLOSED_STATUSES, CLOSING_NOTE_REQUIRED, Severity, Tag, VulnStatus

CVSS_VECTOR_RE = re.compile(r"^CVSS:(3\.[01]|4\.0)/[A-Za-z]{1,3}:[A-Za-z]{1,3}(/[A-Za-z]{1,3}:[A-Za-z]{1,3})*$")


def split_tag_names(value):
    return [p.strip() for p in (value or "").split(",") if p.strip()]


class TagFieldsMixin(forms.Form):
    tags = forms.ModelMultipleChoiceField(queryset=Tag.objects.all(), required=False, label="Tags",
                                          widget=forms.CheckboxSelectMultiple)
    new_tags = forms.CharField(required=False, max_length=300, label="Tên tag mới",
                               help_text="Phân cách bằng dấu phẩy. Tag trùng tên "
                                         "(không phân biệt hoa thường) được dùng lại.")

    def clean_new_tags(self):
        names = split_tag_names(self.cleaned_data.get("new_tags"))
        too_long = [n for n in names if len(n) > 50]
        if too_long:
            raise forms.ValidationError("Tên tag tối đa 50 ký tự.")
        return names


class VulnCreateForm(TagFieldsMixin):
    engagement = forms.ModelChoiceField(queryset=None, label="Engagement", empty_label="Chọn engagement")
    title = forms.CharField(label="Tiêu đề", max_length=300)
    severity = forms.ChoiceField(label="Mức độ", choices=Severity.choices, initial=Severity.MEDIUM)
    description = forms.CharField(label="Mô tả", widget=forms.Textarea(attrs={"rows": 8}),
                                  help_text="Markdown. Lưu nháp trước, sau đó chèn ảnh tải lên ở trang Sửa báo cáo.")

    field_order = ["engagement", "title", "severity", "description", "tags", "new_tags"]

    def __init__(self, *args, engagements, fixed_engagement=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["engagement"].queryset = engagements
        self.fields["engagement"].label_from_instance = lambda e: f"{e.application.app_code} · {e.name}"
        self.fixed_engagement = fixed_engagement
        if fixed_engagement is not None:
            self.fields["engagement"].initial = fixed_engagement.pk
            self.fields["engagement"].widget = forms.HiddenInput()

    def clean_engagement(self):
        engagement = self.cleaned_data["engagement"]
        if self.fixed_engagement is not None and engagement.pk != self.fixed_engagement.pk:
            raise forms.ValidationError("Hộp thoại từ trang engagement chỉ nhận engagement đang xem.")
        return engagement

    def clean_description(self):
        value = self.cleaned_data["description"]
        if not value.strip():
            raise forms.ValidationError("Nhập mô tả.")
        return value


class VulnEditForm(TagFieldsMixin):
    revision = forms.IntegerField(widget=forms.HiddenInput)
    title = forms.CharField(label="Tiêu đề", max_length=300)
    engagement = forms.ModelChoiceField(queryset=None, label="Engagement", empty_label=None)
    severity = forms.ChoiceField(label="Mức độ", choices=Severity.choices)
    cvss_score = forms.DecimalField(label="Điểm CVSS", required=False, min_value=Decimal("0.0"),
                                    max_value=Decimal("10.0"), max_digits=3, decimal_places=1)
    cvss_vector = forms.CharField(label="CVSS vector", required=False, max_length=150,
                                  help_text="VD: CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")
    affected_assets = forms.CharField(label="Tài sản bị ảnh hưởng", required=False,
                                      widget=forms.Textarea(attrs={"rows": 3}), help_text="Mỗi dòng một mục.")
    description = forms.CharField(label="Mô tả", widget=forms.Textarea(attrs={"rows": 8}))
    technical_details = forms.CharField(label="Chi tiết kỹ thuật", required=False,
                                        widget=forms.Textarea(attrs={"rows": 8}))
    poc = forms.CharField(label="Proof of Concept", required=False, widget=forms.Textarea(attrs={"rows": 8}))
    impact = forms.CharField(label="Tác động", required=False, widget=forms.Textarea(attrs={"rows": 5}))
    recommendation = forms.CharField(label="Khuyến nghị", required=False, widget=forms.Textarea(attrs={"rows": 5}))

    field_order = ["revision", "title", "engagement", "severity", "cvss_score", "cvss_vector", "affected_assets",
                   "description", "technical_details", "poc", "impact", "recommendation", "tags", "new_tags"]
    markdown_fields = ("description", "technical_details", "poc", "impact", "recommendation")

    def __init__(self, *args, engagements, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["engagement"].queryset = engagements
        self.fields["engagement"].label_from_instance = (
            lambda e: e.name if e.status == "active" else f"{e.name} (đã lưu trữ)"
        )

    def clean_cvss_vector(self):
        value = (self.cleaned_data.get("cvss_vector") or "").strip()
        if value and not CVSS_VECTOR_RE.match(value):
            raise forms.ValidationError("Vector CVSS không đúng định dạng (CVSS:3.1/... hoặc CVSS:4.0/...).")
        return value

    def clean_affected_assets(self):
        items = [line.strip() for line in (self.cleaned_data.get("affected_assets") or "").splitlines()]
        items = [i for i in items if i]
        if any(len(i) > 500 for i in items):
            raise forms.ValidationError("Mỗi tài sản tối đa 500 ký tự.")
        return items

    def clean_description(self):
        value = self.cleaned_data["description"]
        if not value.strip():
            raise forms.ValidationError("Nhập mô tả.")
        return value


class StatusForm(forms.Form):
    revision = forms.IntegerField(widget=forms.HiddenInput)
    status = forms.ChoiceField(label="Trạng thái mới")
    # DEC-09: one note field. Closing (Fixed, Won't fix) makes it mandatory and it becomes the Final comment.
    note = forms.CharField(label="Ghi chú", required=False, widget=forms.Textarea(attrs={"rows": 3}),
                           help_text="Bắt buộc khi chuyển sang Fixed hoặc Won't fix: ghi chú này là kết luận "
                                     "(Final comment) của báo cáo. Các trạng thái khác không bắt buộc. "
                                     "Mọi ghi chú được lưu vào lịch sử trạng thái.")

    def __init__(self, *args, targets, **kwargs):
        super().__init__(*args, **kwargs)
        labels = dict(VulnStatus.choices)
        self.fields["status"].choices = [("", "Chọn trạng thái")] + [(s, labels[s]) for s in targets]

    def clean(self):
        data = super().clean()
        if data.get("status") in CLOSED_STATUSES and not (data.get("note") or "").strip():
            self.add_error("note", CLOSING_NOTE_REQUIRED)
        return data


class AssignForm(forms.Form):
    revision = forms.IntegerField(widget=forms.HiddenInput)
    assignee = forms.ChoiceField(label="Người xử lý", required=False)
    due_date = forms.DateField(label="Hạn xử lý", required=False,
                               widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                               help_text="Tính đến 23:59 ngày được chọn (giờ Việt Nam).")

    def __init__(self, *args, candidates, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignee"].choices = [("", "Chưa phân công")] + [
            (str(u.pk), f"{u.full_name} ({u.email})") for u in candidates
        ]


class CommentForm(forms.Form):
    content = forms.CharField(label="Bình luận", widget=forms.Textarea(attrs={"rows": 3}), max_length=20_000)
    is_internal = forms.BooleanField(label="Nội bộ (Developer không thấy)", required=False)


class UploadForm(forms.Form):
    file = forms.FileField(label="Tệp")
    section = forms.ChoiceField(label="Mục", choices=AttachmentSection.choices, initial=AttachmentSection.POC)


class TagForm(forms.ModelForm):
    class Meta:
        model = Tag
        fields = ["name", "color_hex"]
        labels = {"name": "Tên tag", "color_hex": "Màu"}
        widgets = {"color_hex": forms.TextInput(attrs={"type": "color"})}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        clash = Tag.objects.filter(name__iexact=name).exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError("Đã có tag cùng tên (không phân biệt hoa thường).")
        return name

    def clean_color_hex(self):
        value = self.cleaned_data["color_hex"]
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value or ""):
            raise forms.ValidationError("Màu phải ở dạng #RRGGBB.")
        return value.lower()
