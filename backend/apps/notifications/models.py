from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Notification(BaseModel):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    target_role = models.CharField(max_length=20, blank=True, db_index=True)  # ADMIN/EDITOR/PUBLIC
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    category = models.CharField(
        max_length=40,
        choices=[
            ("FIXTURE_CHANGE", "Fixture Change"),
            ("POSTPONEMENT", "Postponement"),
            ("CANCELLATION", "Cancellation"),
            ("RESCHEDULE", "Rescheduled"),
            ("ANNOUNCEMENT", "Announcement"),
            ("APPROVAL", "Result Approved"),
            ("REJECTION", "Result Rejected"),
            ("CORRECTION", "Correction Request"),
        ],
        default="ANNOUNCEMENT",
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class Announcement(BaseModel):
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="announcements",
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    is_pinned = models.BooleanField(default=False)
    is_public = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )

    class Meta:
        ordering = ["-is_pinned", "-created_at"]


class ImportJob(BaseModel):
    import_type = models.CharField(
        max_length=30,
        choices=[
            ("DEPARTMENTS", "Departments"),
            ("PARTICIPANTS", "Participants"),
            ("TEAMS", "Teams"),
            ("REGISTRATIONS", "Registrations"),
        ],
    )
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    filename = models.CharField(max_length=255)
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    error_rows = models.PositiveIntegerField(default=0)
    imported_rows = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[("PREVIEW", "Previewed"), ("COMPLETED", "Completed"), ("FAILED", "Failed")],
        default="PREVIEW",
    )
    errors = models.JSONField(default=list, blank=True)
    preview_data = models.JSONField(default=list, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )

    class Meta:
        ordering = ["-created_at"]


class BackupRecord(BaseModel):
    backup_type = models.CharField(
        max_length=20,
        choices=[("MANUAL", "Manual"), ("SCHEDULED", "Scheduled"), ("PRE_RESTORE", "Pre-Restore Safety")],
        default="MANUAL",
    )
    engine = models.CharField(max_length=40, default="DJANGO_JSON")
    filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500, blank=True)
    size_bytes = models.BigIntegerField(default=0)
    checksum_sha256 = models.CharField(max_length=64, blank=True)
    record_counts = models.JSONField(default=dict, blank=True)
    is_validated = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        choices=[("COMPLETED", "Completed"), ("FAILED", "Failed")],
        default="COMPLETED",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class RestoreRecord(BaseModel):
    backup = models.ForeignKey(
        BackupRecord,
        on_delete=models.PROTECT,
        related_name="restores",
    )
    restored_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )
    status = models.CharField(
        max_length=20,
        choices=[("COMPLETED", "Completed"), ("FAILED", "Failed")],
        default="COMPLETED",
    )
    confirmation_phrase = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
