import uuid

from django.conf import settings
from django.db import models


class BaseModel(models.Model):
    """Shared base model with UUID PK, timestamps, and optimistic sync version."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    sync_version = models.PositiveIntegerField(default=1)

    class Meta:
        abstract = True


class AuditLog(BaseModel):
    """Immutable audit trail for all security, tournament, result, and backup actions."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    entity_type = models.CharField(max_length=100, db_index=True)
    entity_id = models.CharField(max_length=100, blank=True, db_index=True)
    summary = models.TextField(blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
            models.Index(fields=["action", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.action} on {self.entity_type}:{self.entity_id}"


class TournamentEvent(models.Model):
    """
    Monotonic durable event log for real-time updates.
    Enables WebSocket + cursor-based polling fallback across serverless instances.
    """

    seq_id = models.BigAutoField(primary_key=True)
    event_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    tournament_id = models.UUIDField(null=True, blank=True, db_index=True)
    event_type = models.CharField(max_length=80, db_index=True)
    entity_type = models.CharField(max_length=80, blank=True)
    entity_id = models.CharField(max_length=100, blank=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["seq_id"]
        indexes = [
            models.Index(fields=["tournament_id", "seq_id"]),
        ]

    def __str__(self):
        return f"#{self.seq_id} {self.event_type}"
