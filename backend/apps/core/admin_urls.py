"""Vulntrack administration area at /admin/ (Django's own admin is not mounted, review A-05)."""

from django.urls import path
from django.views.generic import RedirectView

from apps.accounts import admin_views as users
from apps.applications import admin_views as apps
from apps.audit import views as audit
from apps.engagements import admin_views as engagements
from apps.findings import admin_views as findings

app_name = "vtadmin"
urlpatterns = [
    path("", RedirectView.as_view(pattern_name="vtadmin:users"), name="index"),
    path("users/", users.user_list, name="users"),
    path("users/new/", users.user_create, name="user_create"),
    path("users/<uuid:pk>/edit/", users.user_edit, name="user_edit"),
    path("users/<uuid:pk>/status/", users.user_status, name="user_status"),
    path("users/<uuid:pk>/invite/", users.user_invite, name="user_invite"),
    path("applications/", apps.app_list, name="applications"),
    path("applications/new/", apps.app_create, name="app_create"),
    path("applications/<uuid:pk>/edit/", apps.app_edit, name="app_edit"),
    path("applications/<uuid:pk>/status/<str:status>/", apps.app_set_status, name="app_set_status"),
    path("applications/<uuid:pk>/members/", apps.app_members, name="app_members"),
    path("applications/<uuid:pk>/members/add/", apps.app_member_add, name="app_member_add"),
    path("applications/<uuid:pk>/members/<uuid:member_id>/change/", apps.app_member_change,
         name="app_member_change"),
    path("applications/<uuid:pk>/members/<uuid:member_id>/revoke/", apps.app_member_revoke,
         name="app_member_revoke"),
    path("engagements/", engagements.engagement_list, name="engagements"),
    path("engagements/<uuid:pk>/edit/", engagements.engagement_edit, name="engagement_edit"),
    path("engagements/<uuid:pk>/status/<str:status>/", engagements.engagement_set_status,
         name="engagement_set_status"),
    path("vulnerabilities/", findings.vulnerability_list, name="vulnerabilities"),
    path("tags/", findings.tag_list, name="tags"),
    path("tags/<uuid:pk>/edit/", findings.tag_edit, name="tag_edit"),
    path("tags/<uuid:pk>/delete/", findings.tag_delete, name="tag_delete"),
    path("audit/", audit.audit_list, name="audit"),
    path("emails/", audit.email_list, name="emails"),
]
