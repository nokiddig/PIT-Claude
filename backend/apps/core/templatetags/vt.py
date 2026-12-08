"""Template helpers loaded as builtins (settings.TEMPLATES[...]['builtins'])."""

from django import template
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from apps.core import markdown as md

register = template.Library()

SEVERITY_LABELS = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low", "info": "Info"}
STATUS_LABELS = {
    "draft": "Draft", "new": "New", "in_progress": "In progress", "in_review": "In review",
    "fixed": "Fixed", "wont_fix": "Won't fix",
}


@register.simple_tag
def icon(name, cls=""):
    return format_html(
        '<svg class="icon {}" aria-hidden="true" focusable="false"><use href="{}#{}"></use></svg>',
        cls, static("vulntrack/icons.svg"), name,
    )


@register.simple_tag
def severity(value):
    return format_html('<span class="sev sev--{}">{}</span>', value, SEVERITY_LABELS.get(value, value))


@register.simple_tag
def status(value):
    return format_html('<span class="st st--{}">{}</span>', value, STATUS_LABELS.get(value, value))


@register.filter(name="markdown")
def markdown_filter(text):
    from django.utils.safestring import mark_safe

    return mark_safe(md.render(text))  # sanitised by nh3 in apps.core.markdown


@register.filter
def vdate(value):
    if not value:
        return ""
    if hasattr(value, "tzinfo"):
        value = timezone.localtime(value)
    return value.strftime("%d/%m/%Y")


@register.filter
def vdatetime(value):
    if not value:
        return ""
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M")


@register.filter
def isodate(value):
    if not value:
        return ""
    if hasattr(value, "tzinfo"):
        value = timezone.localtime(value)
    return value.strftime("%Y-%m-%d")


@register.simple_tag
def person(user, fallback="—"):
    """Name linking to the profile when the account is active and verified (vulnerability-details.md)."""
    if user is None:
        return fallback
    if user.is_active and user.email_verified_at:
        return format_html(
            '<a class="person" href="{}"><span class="avatar" aria-hidden="true">{}</span>{}</a>',
            reverse("accounts:profile_detail", args=[user.pk]), user.initials, user.full_name,
        )
    return format_html(
        '<span class="person person--inactive"><span class="avatar" aria-hidden="true">{}</span>{}'
        '<small> (đã vô hiệu hóa)</small></span>',
        user.initials, user.full_name,
    )


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def lines(value):
    return "\n".join(value or [])


@register.filter
def approle(value):
    from apps.applications.models import AppRole

    try:
        return AppRole(value).label
    except ValueError:
        return ""


@register.filter
def ago(value):
    """Relative time in Vietnamese; Django's `vi` catalogue does not translate timesince."""
    if not value:
        return ""
    seconds = max(int((timezone.now() - value).total_seconds()), 0)
    if seconds < 60:
        return "vừa xong"
    for size, unit in ((86400, "ngày"), (3600, "giờ"), (60, "phút")):
        if seconds >= size:
            count = seconds // size
            if unit == "ngày" and count > 30:
                return f"ngày {vdate(value)}"
            return f"{count} {unit} trước"
    return ""
