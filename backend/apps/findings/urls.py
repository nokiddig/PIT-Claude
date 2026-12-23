from django.urls import path

from apps.attachments import views as attachment_views

from . import views

app_name = "findings"
urlpatterns = [
    path("", views.vulnerability_list, name="list"),
    path("export/", views.vulnerability_export, name="export"),
    path("new/", views.vulnerability_create, name="create"),
    path("<uuid:pk>/", views.vulnerability_detail, name="detail"),
    path("<uuid:pk>/edit/", views.vulnerability_edit, name="edit"),
    path("<uuid:pk>/status/", views.vulnerability_status, name="status"),
    path("<uuid:pk>/assign/", views.vulnerability_assign, name="assign"),
    path("<uuid:pk>/comments/", views.comment_add, name="comment_add"),
    path("comments/<uuid:pk>/edit/", views.comment_edit, name="comment_edit"),
    path("<uuid:pk>/attachments/", attachment_views.upload, name="upload"),
]
