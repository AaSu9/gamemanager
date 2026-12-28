from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class Group(BaseModel):
    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="groups",
    )
    name = models.CharField(max_length=60)
    code = models.CharField(max_length=16)
    display_order = models.PositiveIntegerField(default=0)
    registrations = models.ManyToManyField(
        "teams.Registration",
        blank=True,
        related_name="groups",
    )

    class Meta:
        ordering = ["display_order", "name"]
        unique_together = [("sport_category", "name")]

    def __str__(self):
        return f"{self.sport_category.name} — {self.name}"


class DrawHistory(BaseModel):
    """
    Auditable, reproducible random knockout draw record.
    Same seed + config + participant order ALWAYS reproduces the exact draw.
    """

    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="draws",
    )
    seed_value = models.CharField(max_length=128)
    is_seeded = models.BooleanField(default=False)
    configuration = models.JSONField(default=dict)
    input_registrations = models.JSONField(default=list)
    pairings = models.JSONField(default=list)
    byes = models.JSONField(default=list)
    verification_hash = models.CharField(max_length=64, blank=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="initiated_draws",
    )
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_draws",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Draw {self.sport_category.name} (seed={self.seed_value})"


class FixtureBatch(BaseModel):
    """Tracks each fixture generation attempt, schedule quality report, and approval."""

    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="fixture_batches",
    )
    format_used = models.CharField(max_length=40)
    algorithm = models.CharField(max_length=80, default="CSP_GREEDY_LOCAL_SEARCH")
    draw = models.ForeignKey(
        DrawHistory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="fixture_batches",
    )
    parameters = models.JSONField(default=dict)
    quality_report = models.JSONField(default=dict)
    conflicts = models.JSONField(default=list)
    is_feasible = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ("DRAFT", "Draft"),
            ("APPROVED", "Approved"),
            ("PUBLISHED", "Published"),
            ("SUPERSEDED", "Superseded"),
        ],
        default="DRAFT",
        db_index=True,
    )
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="generated_fixture_batches",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_fixture_batches",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Batch {self.sport_category.name} [{self.status}]"
