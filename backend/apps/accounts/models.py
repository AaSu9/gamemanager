import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.TextChoices):
    ADMIN = "ADMIN", "Admin"
    EDITOR = "EDITOR", "Editor"
    VIEWER = "VIEWER", "Viewer"


class User(AbstractUser):
    """Custom user model enforcing the three primary SportsWeek Manager roles."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.VIEWER,
        db_index=True,
    )
    phone = models.CharField(max_length=30, blank=True)
    assigned_sports = models.ManyToManyField(
        "sports.Sport",
        blank=True,
        related_name="assigned_editors",
    )
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_admin_role(self) -> bool:
        return self.role == UserRole.ADMIN or self.is_superuser

    @property
    def is_editor_role(self) -> bool:
        return self.role == UserRole.EDITOR

    def __str__(self):
        return f"{self.username} ({self.role})"
