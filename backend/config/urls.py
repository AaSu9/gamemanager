from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    return JsonResponse({"status": "ok", "service": "sportsweek-manager-api"})


def root_info(_request):
    return JsonResponse(
        {
            "status": "ok",
            "service": "SportsWeek Manager API",
            "health": "/api/health/",
            "api_v1": "/api/v1/",
            "admin": "/admin/",
        }
    )


urlpatterns = [
    path("", root_info, name="root-info"),
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/v1/", include("config.api_urls")),
]
