from django.db import models

from apps.core.models import BaseModel


class RankingRule(BaseModel):
    """Configurable championship points per tournament (never hardcoded)."""

    tournament = models.OneToOneField(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="ranking_rule",
    )
    gold_points = models.FloatField(default=10.0)
    silver_points = models.FloatField(default=7.0)
    bronze_points = models.FloatField(default=5.0)
    fourth_points = models.FloatField(default=3.0)
    participation_points = models.FloatField(default=1.0)
    match_win_bonus = models.FloatField(default=0.0)
    extra_positions = models.JSONField(default=dict, blank=True)  # e.g. {"5": 2, "6": 1}
    tie_break_order = models.JSONField(
        default=list,
        blank=True,
        help_text="e.g. ['total_points', 'gold', 'silver', 'bronze']",
    )

    def __str__(self):
        return f"Ranking Rules — {self.tournament.name}"


class Standing(BaseModel):
    """Sport-category standings table (updated strictly from APPROVED results)."""

    sport_category = models.ForeignKey(
        "sports.SportCategory",
        on_delete=models.CASCADE,
        related_name="standings",
    )
    group = models.ForeignKey(
        "fixtures.Group",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="standings",
    )
    registration = models.ForeignKey(
        "teams.Registration",
        on_delete=models.CASCADE,
        related_name="standings",
    )
    played = models.PositiveIntegerField(default=0)
    won = models.PositiveIntegerField(default=0)
    drawn = models.PositiveIntegerField(default=0)
    lost = models.PositiveIntegerField(default=0)
    scored = models.FloatField(default=0.0)
    conceded = models.FloatField(default=0.0)
    difference = models.FloatField(default=0.0)
    points = models.FloatField(default=0.0)
    rank = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["rank", "-points", "-difference", "-scored"]
        unique_together = [("sport_category", "group", "registration")]


class DepartmentRanking(BaseModel):
    """Overall annual department championship leaderboard & medal tally."""

    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="department_rankings",
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        related_name="rankings",
    )
    gold = models.PositiveIntegerField(default=0)
    silver = models.PositiveIntegerField(default=0)
    bronze = models.PositiveIntegerField(default=0)
    fourth = models.PositiveIntegerField(default=0)
    total_medals = models.PositiveIntegerField(default=0)
    total_points = models.FloatField(default=0.0)
    rank = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["rank", "-total_points", "-gold", "-silver", "-bronze"]
        unique_together = [("tournament", "department")]


class Award(BaseModel):
    """Sport-specific and overall championship awards & podium placements."""

    tournament = models.ForeignKey(
        "tournaments.Tournament",
        on_delete=models.CASCADE,
        related_name="awards",
    )
    sport_category = models.ForeignKey(
        "sports.SportCategory",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="awards",
    )
    award_type = models.CharField(
        max_length=40,
        choices=[
            ("GOLD", "Gold / Champion"),
            ("SILVER", "Silver / Runner-Up"),
            ("BRONZE", "Bronze / Third Place"),
            ("FOURTH", "Fourth Place"),
            ("MVP", "MVP / Best Player"),
            ("TOP_SCORER", "Top Scorer"),
            ("BEST_BOWLER", "Best Bowler"),
            ("BEST_GOALKEEPER", "Best Goalkeeper"),
            ("BEST_DEFENDER", "Best Defender"),
            ("FAIR_PLAY", "Fair Play Award"),
            ("BEST_TEAM", "Most Valuable Team"),
            ("CUSTOM", "Custom Award"),
        ],
    )
    title = models.CharField(max_length=160)
    team = models.ForeignKey(
        "teams.Team",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="awards",
    )
    participant = models.ForeignKey(
        "participants.Participant",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="awards",
    )
    department = models.ForeignKey(
        "departments.Department",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="awards",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["sport_category", "award_type", "title"]
