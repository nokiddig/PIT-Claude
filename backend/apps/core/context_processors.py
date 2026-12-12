from django.conf import settings

from apps.accounts.models import Density, Theme

THEME_COOKIE = "vt_theme"
# Set by app.js when the desktop sidebar is collapsed; read here so the page renders collapsed without a flash.
NAV_COOKIE = "vt_nav"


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
        "nav_collapsed": request.COOKIES.get(NAV_COOKIE) == "collapsed",
        "registration_open": settings.REGISTRATION_OPEN,
    }
