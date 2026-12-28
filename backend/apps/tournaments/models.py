from django.db import models

from apps.core.models import BaseModel


class TournamentStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    REGISTRATION = "REGISTRATION", "Registration Open"
    ACTIVE = "ACTIVE", "Active"
    COMPLETED = "COMPLETED", "Completed"
    ARCHIVED = "ARCHIVED", "Archived"


class Tournament(BaseModel):
    """Represents an annual college sports week edition, kept isolated for archival."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    year = models.PositiveIntegerField(db_index=True)
    college_name = models.CharField(max_length=200, default="Annual College Sports Week")
    college_short_name = models.CharField(max_length=40, default="ACSW")
    logo_url = models.URLField(blank=True)
    tagline = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    venue_summary = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=TournamentStatus.choices,
        default=TournamentStatus.DRAFT,
        db_index=True,
    )
    is_current = models.BooleanField(default=False, db_index=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    ranking_methodology = models.TextField(
        blank=True,
        default="Overall department championship combines configurable medal tally and position points. Ties are broken by Gold, Silver, Bronze medals, then total points.",
    )
    settings = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-year", "-start_date"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="tournament_end_date_gte_start_date",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.year})"
