from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("applications/", include("apps.applications.urls")),
    path("engagements/", include("apps.engagements.urls")),
    path("vulnerabilities/", include("apps.findings.urls")),
    path("", include("apps.attachments.urls")),
    path("admin/", include("apps.core.admin_urls")),
]
