from django import forms
from django.contrib.auth import authenticate, password_validation
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm

from .models import Density, GlobalRole, Theme, User, username_validator
from .services import email_domain_allowed, email_in_use


class LoginForm(forms.Form):
    identifier = forms.CharField(label="Tên đăng nhập hoặc email", max_length=254)
    password = forms.CharField(label="Mật khẩu", widget=forms.PasswordInput, strip=False)

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        self.unverified_user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        data = super().clean()
        ident, password = data.get("identifier"), data.get("password")
        if ident and password:
            user = authenticate(self.request, username=ident, password=password)
            if user is None:
                raise forms.ValidationError("Tên đăng nhập/email hoặc mật khẩu không đúng, hoặc tài khoản đã bị khóa.")
            if not user.is_verified:
                self.unverified_user = user
                raise forms.ValidationError(
                    "Email của tài khoản chưa được xác minh. Mở liên kết trong email hoặc gửi lại email xác minh."
                )
            self.user = user
        return data


class RegisterForm(forms.Form):
    full_name = forms.CharField(label="Họ tên", max_length=150)
    username = forms.CharField(
        label="Tên đăng nhập", max_length=100, validators=[username_validator],
        help_text="3–100 ký tự: chữ, số, dấu chấm, gạch dưới, gạch ngang. Không đổi được sau khi tạo.",
    )
    email = forms.EmailField(label="Email", max_length=254)
    password1 = forms.CharField(label="Mật khẩu", widget=forms.PasswordInput, strip=False,
                                help_text="Tối thiểu 8 ký tự, không quá phổ biến, không chỉ gồm số.")
    password2 = forms.CharField(label="Nhập lại mật khẩu", widget=forms.PasswordInput, strip=False)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Tên đăng nhập đã được dùng.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if not email_domain_allowed(email):
            raise forms.ValidationError("Tên miền email này không được phép đăng ký.")
        return email

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Hai mật khẩu không khớp.")
        if p1 and not self.errors:
            probe = User(username=data.get("username", ""), email=data.get("email", ""),
                         full_name=data.get("full_name", ""))
            try:
                password_validation.validate_password(p1, probe)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data


class ResendVerificationForm(forms.Form):
    identifier = forms.CharField(label="Tên đăng nhập hoặc email", max_length=254)


class ProfileForm(forms.Form):
    full_name = forms.CharField(label="Họ tên", max_length=150)
    email = forms.EmailField(label="Email", max_length=254,
                             help_text="Email mới có hiệu lực sau khi bạn mở liên kết xác minh gửi tới địa chỉ đó.")

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if email != self.user.email and email_in_use(email, exclude_user=self.user):
            raise forms.ValidationError("Email đã được dùng cho tài khoản khác.")
        return email


class AppearanceForm(forms.Form):
    ui_theme = forms.ChoiceField(label="Giao diện", choices=Theme.choices, widget=forms.RadioSelect)
    ui_density = forms.ChoiceField(label="Mật độ hiển thị", choices=Density.choices, widget=forms.RadioSelect)


class VtPasswordChangeForm(PasswordChangeForm):
    pass


class VtSetPasswordForm(SetPasswordForm):
    pass


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

class AdminUserCreateForm(forms.Form):
    INVITE, PASSWORD = "invite", "password"

    username = forms.CharField(label="Tên đăng nhập", max_length=100, validators=[username_validator])
    email = forms.EmailField(label="Email", max_length=254)
    full_name = forms.CharField(label="Họ tên", max_length=150)
    global_role = forms.ChoiceField(label="Vai trò toàn cục", choices=GlobalRole.choices,
                                    initial=GlobalRole.DEVELOPER)
    activation = forms.ChoiceField(
        label="Cách kích hoạt", widget=forms.RadioSelect, initial=INVITE,
        choices=[(INVITE, "Gửi thư mời qua email"), (PASSWORD, "Đặt mật khẩu ngay")],
        help_text="Thư mời: người dùng tự đặt mật khẩu qua liên kết (72 giờ), việc đó xác minh email. "
                  "Đặt mật khẩu ngay: tài khoản đăng nhập được luôn, email được coi là đã xác minh; "
                  "bạn tự báo mật khẩu cho người dùng.",
    )
    password1 = forms.CharField(label="Mật khẩu", widget=forms.PasswordInput, strip=False, required=False,
                                help_text="Tối thiểu 8 ký tự, không quá phổ biến, không chỉ gồm số, "
                                          "không giống tên đăng nhập, email hay họ tên.")
    password2 = forms.CharField(label="Nhập lại mật khẩu", widget=forms.PasswordInput, strip=False,
                                required=False)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Tên đăng nhập đã tồn tại.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if email_in_use(email):
            raise forms.ValidationError("Email đã được dùng cho tài khoản khác.")
        return email

    def clean(self):
        data = super().clean()
        if data.get("activation") != self.PASSWORD:
            # A password typed before switching back to the invitation must not reach the account.
            data["password1"] = data["password2"] = ""
            return data
        p1, p2 = data.get("password1"), data.get("password2")
        if not p1:
            self.add_error("password1", "Nhập mật khẩu cho tài khoản.")
        elif not p2:
            self.add_error("password2", "Nhập lại mật khẩu.")
        elif p1 != p2:
            self.add_error("password2", "Hai mật khẩu không khớp.")
        else:
            probe = User(username=data.get("username", ""), email=data.get("email", ""),
                         full_name=data.get("full_name", ""))
            try:
                password_validation.validate_password(p1, probe)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data

    def service_kwargs(self):
        data = self.cleaned_data
        return {
            "username": data["username"], "email": data["email"], "full_name": data["full_name"],
            "global_role": data["global_role"], "password": data["password1"] or None,
        }


class AdminUserEditForm(forms.Form):
    full_name = forms.CharField(label="Họ tên", max_length=150)
    email = forms.EmailField(label="Email", max_length=254,
                             help_text="Đổi email sẽ gửi liên kết xác minh tới địa chỉ mới; "
                                       "email cũ giữ nguyên đến khi xác minh.")
    global_role = forms.ChoiceField(label="Vai trò toàn cục", choices=GlobalRole.choices)

    def __init__(self, target, *args, **kwargs):
        self.target = target
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if email != self.target.email and email_in_use(email, exclude_user=self.target):
            raise forms.ValidationError("Email đã được dùng cho tài khoản khác.")
        return email


class UserStatusForm(forms.Form):
    is_active = forms.TypedChoiceField(
        label="Trạng thái", choices=[("1", "Đang hoạt động"), ("0", "Vô hiệu hóa")],
        coerce=lambda v: v == "1", widget=forms.RadioSelect,
    )
