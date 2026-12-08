from django import forms

from .models import Engagement


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class EngagementForm(forms.ModelForm):
    application = forms.ModelChoiceField(queryset=None, label="Application", required=False,
                                         empty_label="Chọn application")

    class Meta:
        model = Engagement
        fields = ["name", "start_date", "end_date", "scope", "final_comment"]
        labels = {
            "name": "Tên đợt kiểm thử", "start_date": "Ngày bắt đầu", "end_date": "Ngày kết thúc",
            "scope": "Phạm vi kiểm thử", "final_comment": "Nhận xét tổng kết",
        }
        help_texts = {
            "scope": "URL, IP, tính năng trong phạm vi. Chỉ nhóm nội bộ thấy.",
            "final_comment": "Kết luận của đợt. Chỉ nhóm nội bộ thấy.",
            "end_date": "Bỏ trống nếu chưa xác định.",
        }
        widgets = {
            "start_date": DateInput(), "end_date": DateInput(),
            "scope": forms.Textarea(attrs={"rows": 4}), "final_comment": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, applications=None, **kwargs):
        super().__init__(*args, **kwargs)
        if applications is None:
            del self.fields["application"]
        else:
            self.fields["application"].queryset = applications
            self.fields["application"].required = True
            self.fields["application"].label_from_instance = lambda a: f"{a.app_code} · {a.name}"
            self.order_fields(["application"])

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.")
        return data
