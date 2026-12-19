from django.urls import path

from apps.engagements import views as engagement_views

from . import views

app_name = "applications"
urlpatterns = [
    path("", views.application_list, name="list"),
    path("<uuid:pk>/", views.application_detail, name="detail"),
    path("<uuid:pk>/edit/", views.application_edit, name="edit"),
    path("<uuid:pk>/members/", views.member_add, name="member_add"),
    path("<uuid:app_pk>/engagements/new/", engagement_views.engagement_create, name="engagement_create"),
]
