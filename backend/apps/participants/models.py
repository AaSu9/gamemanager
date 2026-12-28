from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Gender(models.TextChoices):
    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"
    OTHER = "OTHER", "Other"


class Participant(BaseModel):
    """
    Central student identity shared across ALL sports and tournaments.
    Prevents duplicates and enables cross-sport scheduling conflict detection.
    Private fields (email, phone, student_id) are NEVER exposed in public APIs.
    """

    student_id = models.CharField(max_length=60, unique=True, db_index=True)
    full_name = models.CharField(max_length=180, db_index=True)
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="participants",
    )
    gender = models.CharField(max_length=12, choices=Gender.choices, default=Gender.MALE)
    semester = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["full_name"]
        indexes = [
            models.Index(fields=["department", "full_name"]),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.student_id})"


class ParticipantReconciliationLog(BaseModel):
    """Audits admin merges of duplicate participant identities."""

    primary_student_id = models.CharField(max_length=60)
    merged_student_id = models.CharField(max_length=60)
    merged_name = models.CharField(max_length=180)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )
    reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
