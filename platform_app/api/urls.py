"""URL configuration for platform information endpoints."""

from django.urls import path

from .views import BaseInfoView

urlpatterns = [
    path("base-info/", BaseInfoView.as_view(), name="base-info"),
]
