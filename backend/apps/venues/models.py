from django.db import models

from apps.core.models import BaseModel


class Venue(BaseModel):
    name = models.CharField(max_length=160, unique=True)
    code = models.CharField(max_length=30, unique=True)
    venue_type = models.CharField(max_length=80, default="Court")
    location = models.CharField(max_length=200, blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    compatible_sports = models.ManyToManyField(
        "sports.Sport",
        blank=True,
        related_name="venues",
    )
    open_time = models.TimeField(default="07:00")
    close_time = models.TimeField(default="18:00")
    under_maintenance = models.BooleanField(default=False, db_index=True)
    restrictions = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class VenueAvailability(BaseModel):
    """Per-date override for venue opening hours or blocking."""

    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name="availabilities")
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["date", "start_time"]
        unique_together = [("venue", "date", "start_time", "end_time")]
