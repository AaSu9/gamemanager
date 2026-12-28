from django.db import models

from apps.core.models import BaseModel


class RegistrationStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    WITHDRAWN = "WITHDRAWN", "Withdrawn"


class Team(BaseModel):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="teams",
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="teams",
    )
    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="teams",
    )
    logo_url = models.URLField(blank=True)
    captain = models.ForeignKey(
        "participants.Participant",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="captained_teams",
    )
    registration_status = models.CharField(
        max_length=20,
        choices=RegistrationStatus.choices,
        default=RegistrationStatus.APPROVED,
    )
    is_eligible = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True, db_index=True)
    seed = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["sport_category", "name"]
        unique_together = [("tournament", "sport_category", "name")]

    def __str__(self):
        return f"{self.name} ({self.department.code})"


class TeamMember(BaseModel):
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="members")
    participant = models.ForeignKey(
        "participants.Participant",
        on_delete=models.PROTECT,
        related_name="team_memberships",
    )
    jersey_number = models.PositiveIntegerField(null=True, blank=True)
    role = models.CharField(
        max_length=20,
        choices=[
            ("PLAYER", "Player"),
            ("CAPTAIN", "Captain"),
            ("SUBSTITUTE", "Substitute"),
        ],
        default="PLAYER",
    )
    position = models.CharField(max_length=60, blank=True)

    class Meta:
        unique_together = [("team", "participant")]
        ordering = ["role", "jersey_number", "participant__full_name"]

    def __str__(self):
        return f"{self.participant.full_name} — {self.team.name}"


class Registration(BaseModel):
    """Links either a Team or an individual Participant to a SportCategory."""

    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    team = models.ForeignKey(
        Team,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    participant = models.ForeignKey(
        "participants.Participant",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    seed = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=RegistrationStatus.choices,
        default=RegistrationStatus.APPROVED,
        db_index=True,
    )
    is_eligible = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["seed", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(team__isnull=False, participant__isnull=True)
                    | models.Q(team__isnull=True, participant__isnull=False)
                ),
                name="registration_exactly_one_team_or_participant",
            ),
        ]

    @property
    def display_name(self) -> str:
        if self.team_id:
            return self.team.name
        if self.participant_id:
            return self.participant.full_name
        return "Unassigned"

    def __str__(self):
        return f"{self.display_name} -> {self.sport_category.name}"
