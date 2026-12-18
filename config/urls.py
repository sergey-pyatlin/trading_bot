from django.contrib import admin
from django.urls import path

from config.health import api_root, live, ready

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/live/", live, name="health-live"),
    path("health/ready/", ready, name="health-ready"),
    path("api/v1/", api_root, name="api-v1-root"),
]
