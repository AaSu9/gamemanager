from django.db import models

from apps.core.models import BaseModel


class CompetitionType(models.TextChoices):
    TEAM = "TEAM", "Team"
    INDIVIDUAL = "INDIVIDUAL", "Individual"
    BOTH = "BOTH", "Team & Individual"


class ParticipantCategory(models.TextChoices):
    BOYS = "BOYS", "Boys"
    GIRLS = "GIRLS", "Girls"
    MIXED = "MIXED", "Mixed"
    OPEN = "OPEN", "Open"


class TournamentFormat(models.TextChoices):
    KNOCKOUT = "KNOCKOUT", "Knockout"
    SINGLE_ROUND_ROBIN = "SINGLE_ROUND_ROBIN", "Single Round Robin"
    DOUBLE_ROUND_ROBIN = "DOUBLE_ROUND_ROBIN", "Double Round Robin"
    LEAGUE_KNOCKOUT = "LEAGUE_KNOCKOUT", "League + Knockout"
    GROUP_KNOCKOUT = "GROUP_KNOCKOUT", "Group Stage + QF + SF + Final"
    BEST_OF = "BEST_OF", "Best-of Series"


class Sport(BaseModel):
    """Dynamic sport definition — new sports require zero code changes."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default="trophy")
    accent_color = models.CharField(max_length=20, default="#38bdf8")
    competition_type = models.CharField(
        max_length=20,
        choices=CompetitionType.choices,
        default=CompetitionType.TEAM,
    )
    players_on_field = models.PositiveIntegerField(default=5)
    min_team_size = models.PositiveIntegerField(default=1)
    max_team_size = models.PositiveIntegerField(default=12)
    max_substitutes = models.PositiveIntegerField(default=5)
    default_match_duration_min = models.PositiveIntegerField(default=40)
    default_buffer_min = models.PositiveIntegerField(default=10)
    default_rest_min = models.PositiveIntegerField(default=30)
    default_format = models.CharField(
        max_length=30,
        choices=TournamentFormat.choices,
        default=TournamentFormat.KNOCKOUT,
    )
    scoring_type = models.CharField(
        max_length=40,
        default="GENERIC_POINTS",
        help_text="e.g. FUTSAL, CRICKET, BASKETBALL, VOLLEYBALL, BADMINTON, TABLE_TENNIS, CHESS, TUG_OF_WAR, GENERIC_POINTS",
    )
    scoring_schema = models.JSONField(
        default=dict,
        blank=True,
        help_text="Dynamic scoring form fields definition for this sport.",
    )
    tie_break_rules = models.JSONField(
        default=list,
        blank=True,
        help_text="Ordered list of tie-breaker keys, e.g. ['points', 'goal_diff', 'goals_for', 'head_to_head']",
    )
    award_templates = models.JSONField(
        default=list,
        blank=True,
        help_text="Applicable awards for this sport, e.g. ['MVP', 'Top Goal Scorer', 'Best Goalkeeper']",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class StatDefinition(BaseModel):
    """Configurable per-sport statistic definitions (only shown for that sport)."""

    sport = models.ForeignKey(Sport, on_delete=models.CASCADE, related_name="stat_definitions")
    key = models.CharField(max_length=60)
    label = models.CharField(max_length=100)
    scope = models.CharField(
        max_length=20,
        choices=[("PLAYER", "Player"), ("TEAM", "Team")],
        default="PLAYER",
    )
    data_type = models.CharField(
        max_length=20,
        choices=[("INT", "Integer"), ("FLOAT", "Decimal"), ("BOOL", "Boolean")],
        default="INT",
    )
    is_leaderboard = models.BooleanField(default=True)
    sort_order = models.CharField(
        max_length=10,
        choices=[("DESC", "Highest First"), ("ASC", "Lowest First")],
        default="DESC",
    )
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "label"]
        unique_together = [("sport", "key")]

    def __str__(self):
        return f"{self.sport.name} — {self.label}"


class SportCategory(BaseModel):
    """
    A specific competition event within a Tournament (e.g. Futsal - Boys, Badminton - Girls).
    Holds format, group/advancement config, and scheduling defaults.
    """

    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="sport_categories",
    )
    sport = models.ForeignKey(
        Sport,
        on_delete=models.PROTECT,
        related_name="tournament_categories",
    )
    name = models.CharField(max_length=160)
    category = models.CharField(
        max_length=20,
        choices=ParticipantCategory.choices,
        default=ParticipantCategory.OPEN,
    )
    competition_type = models.CharField(
        max_length=20,
        choices=CompetitionType.choices,
        default=CompetitionType.TEAM,
    )
    tournament_format = models.CharField(
        max_length=30,
        choices=TournamentFormat.choices,
        default=TournamentFormat.KNOCKOUT,
    )
    department_based = models.BooleanField(default=True)
    match_duration_min = models.PositiveIntegerField(default=40)
    buffer_min = models.PositiveIntegerField(default=10)
    min_rest_min = models.PositiveIntegerField(default=30)
    num_groups = models.PositiveIntegerField(default=0)
    teams_per_group = models.PositiveIntegerField(default=0)
    advancing_per_group = models.PositiveIntegerField(default=2)
    best_of_count = models.PositiveIntegerField(default=3)
    win_points = models.FloatField(default=3.0)
    draw_points = models.FloatField(default=1.0)
    loss_points = models.FloatField(default=0.0)
    is_published = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True)
    config = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["sport__name", "category", "name"]
        unique_together = [("tournament", "sport", "name")]

    def __str__(self):
        return f"{self.tournament.year} {self.name}"
