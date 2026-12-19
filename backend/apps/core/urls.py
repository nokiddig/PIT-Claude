from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("", views.home, name="home"),
    path("search/", views.search, name="search"),
    path("guide/", views.guide, name="guide"),
    path("markdown/preview/", views.markdown_preview, name="markdown_preview"),
    path("healthz", views.healthz, name="healthz"),
]
