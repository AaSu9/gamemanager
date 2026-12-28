from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class MatchStatus(models.TextChoices):
    UPCOMING = "UPCOMING", "Upcoming"
    SCHEDULED = "SCHEDULED", "Scheduled"
    READY = "READY", "Ready"
    LIVE = "LIVE", "Live"
    COMPLETED = "COMPLETED", "Completed"
    POSTPONED = "POSTPONED", "Postponed"
    CANCELLED = "CANCELLED", "Cancelled"
    INTERRUPTED = "INTERRUPTED", "Interrupted"
    ABANDONED = "ABANDONED", "Abandoned"
    AWAITING_APPROVAL = "AWAITING_APPROVAL", "Awaiting Approval"
    APPROVED = "APPROVED", "Approved"


class Match(BaseModel):
    match_code = models.CharField(max_length=40, unique=True, db_index=True)
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="matches",
    )
    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="matches",
    )
    fixture_batch = models.ForeignKey(
        "fixtures.FixtureBatch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="matches",
    )
    group = models.ForeignKey(
        "fixtures.Group",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="matches",
    )
    stage = models.CharField(
        max_length=40,
        default="KNOCKOUT",
        help_text="GROUP, LEAGUE, ROUND_OF_16, QUARTERFINAL, SEMIFINAL, THIRD_PLACE, FINAL, SERIES",
    )
    round_number = models.PositiveIntegerField(default=1)
    round_label = models.CharField(max_length=80, blank=True)
    match_number = models.PositiveIntegerField(default=1)
    series_game = models.PositiveIntegerField(null=True, blank=True)

    # Progression links (knockout brackets)
    next_match = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="previous_matches",
    )
    next_slot = models.PositiveSmallIntegerField(null=True, blank=True)  # 1 or 2

    # Schedule
    venue = models.ForeignKey(
        "venues.Venue",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="matches",
    )
    scheduled_date = models.DateField(null=True, blank=True, db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    expected_duration_min = models.PositiveIntegerField(default=40)

    status = models.CharField(
        max_length=25,
        choices=MatchStatus.choices,
        default=MatchStatus.UPCOMING,
        db_index=True,
    )
    assigned_editor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_matches",
    )
    is_published = models.BooleanField(default=False, db_index=True)
    is_bye = models.BooleanField(default=False)

    # Official APPROVED live/final score summary (never mutated by pending drafts)
    live_score_data = models.JSONField(default=dict, blank=True)
    official_score_data = models.JSONField(default=dict, blank=True)
    official_winner = models.ForeignKey(
        "teams.Registration",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="won_matches",
    )
    is_draw = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["scheduled_date", "start_time", "round_number", "match_number"]
        indexes = [
            models.Index(fields=["tournament", "status"]),
            models.Index(fields=["venue", "scheduled_date", "start_time"]),
        ]

    def __str__(self):
        return f"{self.match_code} ({self.sport_category.name} — {self.status})"


class MatchParticipant(BaseModel):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="participants")
    registration = models.ForeignKey(
        "teams.Registration",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="match_appearances",
    )
    slot = models.PositiveSmallIntegerField()  # 1 or 2
    placeholder_label = models.CharField(max_length=120, blank=True)  # e.g. "Winner of QF1"
    score_display = models.CharField(max_length=60, blank=True)
    numeric_score = models.FloatField(null=True, blank=True)
    is_winner = models.BooleanField(default=False)

    class Meta:
        ordering = ["slot"]
        unique_together = [("match", "slot")]

    @property
    def display_name(self) -> str:
        if self.registration_id:
            return self.registration.display_name
        return self.placeholder_label or "TBD"

    def __str__(self):
        return f"{self.match.match_code} Slot {self.slot}: {self.display_name}"


class MatchStatusHistory(BaseModel):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="status_history")
    old_status = models.CharField(max_length=25, blank=True)
    new_status = models.CharField(max_length=25)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
    )
    reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class RescheduleHistory(BaseModel):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="reschedule_history")
    old_venue = models.ForeignKey(
        "venues.Venue", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    old_date = models.DateField(null=True, blank=True)
    old_start_time = models.TimeField(null=True, blank=True)
    new_venue = models.ForeignKey(
        "venues.Venue", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    new_date = models.DateField(null=True, blank=True)
    new_start_time = models.TimeField(null=True, blank=True)
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=[("PROPOSED", "Proposed"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")],
        default="APPROVED",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]


class SubmissionStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PENDING = "PENDING", "Pending Admin Approval"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    SUPERSEDED = "SUPERSEDED", "Superseded by Correction"


class ResultSubmission(BaseModel):
    """
    Holds every result draft, submission, and superseded historical result.
    PENDING/DRAFT/REJECTED submissions NEVER change official standings.
    """

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="result_submissions")
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="result_submissions",
    )
    status = models.CharField(
        max_length=20,
        choices=SubmissionStatus.choices,
        default=SubmissionStatus.DRAFT,
        db_index=True,
    )
    scoring_type = models.CharField(max_length=40)
    score_data = models.JSONField(default=dict)
    player_stats_data = models.JSONField(default=list, blank=True)
    winner = models.ForeignKey(
        "teams.Registration",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submitted_wins",
    )
    is_draw = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    is_correction = models.BooleanField(default=False)
    correction_reason = models.TextField(blank=True)
    supersedes = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="superseded_by",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["match"],
                condition=models.Q(status="APPROVED"),
                name="unique_approved_result_per_match",
            ),
        ]

    def __str__(self):
        return f"Result {self.match.match_code} [{self.status}]"


class ResultApproval(BaseModel):
    submission = models.OneToOneField(
        ResultSubmission,
        on_delete=models.CASCADE,
        related_name="approval",
    )
    decision = models.CharField(
        max_length=20,
        choices=[("APPROVED", "Approved"), ("REJECTED", "Rejected")],
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="result_reviews",
    )
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class PlayerStat(BaseModel):
    """Official approved player statistics (only populated after Admin approval)."""

    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="player_stats",
    )
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="player_stats")
    sport = models.ForeignKey("sports.Sport", on_delete=models.CASCADE, related_name="player_stats")
    participant = models.ForeignKey(
        "participants.Participant",
        on_delete=models.CASCADE,
        related_name="stats",
    )
    team = models.ForeignKey(
        "teams.Team",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="player_stats",
    )
    stat_key = models.CharField(max_length=60, db_index=True)
    value = models.FloatField(default=0.0)

    class Meta:
        unique_together = [("match", "participant", "stat_key")]
        indexes = [
            models.Index(fields=["tournament", "sport", "stat_key"]),
        ]
