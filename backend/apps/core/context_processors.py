from django.conf import settings

from apps.accounts.models import Density, Theme

THEME_COOKIE = "vt_theme"


def ui(request):
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        theme, density = user.ui_theme, user.ui_density
    else:
        theme = request.COOKIES.get(THEME_COOKIE, Theme.SYSTEM)
        if theme not in Theme.values:
            theme = Theme.SYSTEM
        density = Density.COMFORTABLE
    return {
        "ui_theme": theme,
        "ui_density": density,
        "themes": Theme.choices,
        "registration_open": settings.REGISTRATION_OPEN,
    }
