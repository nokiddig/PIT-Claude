from django.urls import path

from . import views

app_name = "attachments"
urlpatterns = [
    path("attachments/<uuid:pk>/content", views.content, name="content"),
    path("attachments/<uuid:pk>/delete/", views.delete, name="delete"),
]
