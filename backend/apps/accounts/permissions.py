from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.accounts.models import UserRole


class IsAdminRole(BasePermission):
    """Allow access only to authenticated Admin users."""

    message = "Admin privileges are required for this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.role == UserRole.ADMIN or user.is_superuser)
        )


class IsEditorOrAdmin(BasePermission):
    """Allow access to authenticated Editors or Admins."""

    message = "Editor or Admin privileges are required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.role in (UserRole.EDITOR, UserRole.ADMIN) or user.is_superuser)
        )


class IsAdminOrReadOnly(BasePermission):
    """Public read-only, Admin write."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.role == UserRole.ADMIN or user.is_superuser)
        )
