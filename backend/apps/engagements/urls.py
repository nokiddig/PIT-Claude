from django.urls import path

from apps.findings import views as finding_views

from . import views

app_name = "engagements"
urlpatterns = [
    path("", views.engagement_list, name="list"),
    path("new/", views.engagement_create, name="create"),
    path("<uuid:pk>/", views.engagement_detail, name="detail"),
    path("<uuid:pk>/edit/", views.engagement_edit, name="edit"),
    path("<uuid:pk>/export/", views.engagement_export, name="export"),
    path("<uuid:engagement_pk>/vulnerabilities/new/", finding_views.vulnerability_create, name="vuln_create"),
]
