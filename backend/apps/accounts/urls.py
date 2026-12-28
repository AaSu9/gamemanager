from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    AdminUserViewSet,
    CsrfCookieView,
    LoginView,
    LogoutView,
    MeView,
)

router = DefaultRouter()
router.register("admin/users", AdminUserViewSet, basename="admin-users")

urlpatterns = [
    path("auth/csrf/", CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("", include(router.urls)),
]
