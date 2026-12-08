import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

username_validator = RegexValidator(
    regex=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,99}$",
    message=("Tên đăng nhập dài 3–100 ký tự, gồm chữ, số, dấu chấm, gạch dưới hoặc gạch ngang, "
             "bắt đầu bằng chữ hoặc số."),
)


class GlobalRole(models.TextChoices):
    ADMIN = "admin", "Admin"
    LEAD = "lead", "Lead"
    PENTESTER = "pentester", "Pentester"
    DEVELOPER = "developer", "Developer"


INTERNAL_ROLES = frozenset({GlobalRole.ADMIN, GlobalRole.LEAD, GlobalRole.PENTESTER})


class Theme(models.TextChoices):
    """User-selectable UI themes. Each value maps to a `[data-theme]` block in tokens.css."""

    SYSTEM = "system", "Theo hệ thống"
    LIGHT = "light", "Hồ sơ sáng"
    DARK = "dark", "Phòng lab tối"
    BLUEPRINT = "blueprint", "Bản vẽ"
    CONTRAST = "contrast", "Tương phản cao"


class Density(models.TextChoices):
    COMFORTABLE = "comfortable", "Thoáng"
    COMPACT = "compact", "Gọn"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, username, email, full_name, password=None, **extra):
        if not username or not email:
            raise ValueError("username and email are required")
        user = self.model(
            username=username,
            email=self.normalize_email(email).lower(),
            full_name=full_name,
            **extra,
        )
        user.set_password(password) if password else user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, full_name, password=None, **extra):
        extra.setdefault("global_role", GlobalRole.ADMIN)
        extra.setdefault("email_verified_at", timezone.now())
        return self.create_user(username, email, full_name, password, **extra)

    def get_by_natural_key(self, username):
        return self.get(username__iexact=username)


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(max_length=100, validators=[username_validator])
    email = models.EmailField(max_length=254)
    full_name = models.CharField(max_length=150)
    global_role = models.CharField(max_length=20, choices=GlobalRole.choices, default=GlobalRole.DEVELOPER)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    # Additions required by the architecture (review E-01).
    email_verified_at = models.DateTimeField(null=True, blank=True)
    pending_email = models.EmailField(max_length=254, blank=True, default="")
    session_epoch = models.PositiveIntegerField(default=0)
    ui_theme = models.CharField(max_length=20, choices=Theme.choices, default=Theme.SYSTEM)
    ui_density = models.CharField(max_length=20, choices=Density.choices, default=Density.COMFORTABLE)

    objects = UserManager()

    USERNAME_FIELD = "username"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["email", "full_name"]

    class Meta:
        db_table = "users"
        ordering = ["full_name", "username"]
        constraints = [
            models.UniqueConstraint(Lower("username"), name="uq_users_username_lower"),
            models.UniqueConstraint(Lower("email"), name="idx_users_email_lower"),
            models.CheckConstraint(
                condition=models.Q(global_role__in=GlobalRole.values), name="chk_users_global_role"
            ),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.username})"

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        self.pending_email = (self.pending_email or "").strip().lower()
        super().save(*args, **kwargs)

    # Role helpers ---------------------------------------------------------
    @property
    def is_admin(self):
        return self.global_role == GlobalRole.ADMIN

    @property
    def is_lead(self):
        return self.global_role == GlobalRole.LEAD

    @property
    def is_pentester(self):
        return self.global_role == GlobalRole.PENTESTER

    @property
    def is_developer(self):
        return self.global_role == GlobalRole.DEVELOPER

    @property
    def is_internal(self):
        return self.global_role in INTERNAL_ROLES

    @property
    def is_verified(self):
        return self.email_verified_at is not None

    @property
    def initials(self):
        parts = [p for p in self.full_name.split() if p]
        if not parts:
            return self.username[:2].upper()
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()
