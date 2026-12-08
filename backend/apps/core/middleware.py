from django.contrib.auth import logout

CSP = "; ".join([
    "default-src 'self'",
    "img-src 'self' https: data:",
    "style-src 'self'",
    "style-src-attr 'unsafe-inline'",  # only for validated colour custom properties (tags, severity)
    "script-src 'self'",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])


class SessionEpochMiddleware:
    """Invalidate every session of a user whose epoch was bumped (deactivation, email change)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            if request.session.get("epoch") != user.session_epoch:
                logout(request)
        return self.get_response(request)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if not request.path.startswith("/static/"):
            # Business pages and files depend on permissions: never cache them anywhere.
            response.headers.setdefault("Cache-Control", "private, no-store")
        return response
