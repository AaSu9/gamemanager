from datetime import date, time

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.accounts.models import User, UserRole
from apps.departments.models import Department
from apps.rankings.models import RankingRule
from apps.sports.models import (
    CompetitionType,
    ParticipantCategory,
    Sport,
    SportCategory,
    StatDefinition,
    TournamentFormat,
)
from apps.tournaments.models import Tournament, TournamentStatus
from apps.venues.models import Venue

SPORTS_DATA = [
    {
        "name": "Futsal",
        "icon": "circle-dot",
        "accent_color": "#22c55e",
        "competition_type": CompetitionType.TEAM,
        "players_on_field": 5,
        "min_team_size": 5,
        "max_team_size": 10,
        "max_substitutes": 5,
        "default_match_duration_min": 40,
        "default_buffer_min": 10,
        "default_rest_min": 45,
        "default_format": TournamentFormat.GROUP_KNOCKOUT,
        "scoring_type": "FUTSAL",
        "scoring_schema": {
            "fields": ["goals_a", "goals_b", "yellow_cards_a", "yellow_cards_b", "red_cards_a", "red_cards_b", "penalties_a", "penalties_b"],
            "unit": "goals",
        },
        "tie_break_rules": ["points", "goal_diff", "goals_for", "head_to_head"],
        "award_templates": ["Top Goal Scorer", "Best Goalkeeper", "Best Defender", "MVP", "Fair Play Award"],
        "stats": [
            ("goals", "Goals", "INT", True, "DESC"),
            ("assists", "Assists", "INT", True, "DESC"),
            ("yellow_cards", "Yellow Cards", "INT", False, "ASC"),
            ("red_cards", "Red Cards", "INT", False, "ASC"),
            ("saves", "Goalkeeper Saves", "INT", True, "DESC"),
            ("clean_sheet", "Clean Sheets", "INT", True, "DESC"),
        ],
    },
    {
        "name": "Cricket",
        "icon": "flame",
        "accent_color": "#f59e0b",
        "competition_type": CompetitionType.TEAM,
        "players_on_field": 11,
        "min_team_size": 11,
        "max_team_size": 15,
        "max_substitutes": 4,
        "default_match_duration_min": 120,
        "default_buffer_min": 20,
        "default_rest_min": 90,
        "default_format": TournamentFormat.LEAGUE_KNOCKOUT,
        "scoring_type": "CRICKET",
        "scoring_schema": {
            "fields": ["runs_a", "wickets_a", "overs_a", "extras_a", "runs_b", "wickets_b", "overs_b", "extras_b", "player_of_match"],
            "unit": "runs",
        },
        "tie_break_rules": ["points", "net_run_rate", "head_to_head"],
        "award_templates": ["Highest Run Scorer", "Highest Wicket Taker", "Player of the Tournament", "Fair Play Award"],
        "stats": [
            ("runs", "Runs", "INT", True, "DESC"),
            ("balls_faced", "Balls Faced", "INT", False, "DESC"),
            ("wickets", "Wickets", "INT", True, "DESC"),
            ("overs_bowled", "Overs Bowled", "FLOAT", False, "DESC"),
            ("runs_conceded", "Runs Conceded", "INT", False, "ASC"),
            ("catches", "Catches", "INT", True, "DESC"),
        ],
    },
    {
        "name": "Basketball",
        "icon": "dribbble",
        "accent_color": "#f97316",
        "competition_type": CompetitionType.TEAM,
        "players_on_field": 5,
        "min_team_size": 5,
        "max_team_size": 12,
        "max_substitutes": 7,
        "default_match_duration_min": 40,
        "default_buffer_min": 10,
        "default_rest_min": 45,
        "default_format": TournamentFormat.KNOCKOUT,
        "scoring_type": "BASKETBALL",
        "scoring_schema": {
            "fields": ["points_a", "points_b", "quarters_a", "quarters_b", "fouls_a", "fouls_b"],
            "unit": "points",
        },
        "tie_break_rules": ["points", "point_diff", "points_for", "head_to_head"],
        "award_templates": ["MVP", "Top Scorer", "Best Defender"],
        "stats": [
            ("points", "Points", "INT", True, "DESC"),
            ("rebounds", "Rebounds", "INT", True, "DESC"),
            ("assists", "Assists", "INT", True, "DESC"),
            ("steals", "Steals", "INT", True, "DESC"),
            ("blocks", "Blocks", "INT", True, "DESC"),
            ("fouls", "Fouls", "INT", False, "ASC"),
        ],
    },
    {
        "name": "Volleyball",
        "icon": "volleyball",
        "accent_color": "#38bdf8",
        "competition_type": CompetitionType.TEAM,
        "players_on_field": 6,
        "min_team_size": 6,
        "max_team_size": 12,
        "max_substitutes": 6,
        "default_match_duration_min": 50,
        "default_buffer_min": 10,
        "default_rest_min": 40,
        "default_format": TournamentFormat.GROUP_KNOCKOUT,
        "scoring_type": "VOLLEYBALL",
        "scoring_schema": {
            "fields": ["sets_a", "sets_b", "set_scores"],
            "unit": "sets",
        },
        "tie_break_rules": ["points", "set_ratio", "point_ratio", "head_to_head"],
        "award_templates": ["MVP", "Best Spiker", "Best Setter", "Best Libero"],
        "stats": [
            ("points", "Points Won", "INT", True, "DESC"),
            ("aces", "Service Aces", "INT", True, "DESC"),
            ("blocks", "Blocks", "INT", True, "DESC"),
        ],
    },
    {
        "name": "Badminton",
        "icon": "feather",
        "accent_color": "#a855f7",
        "competition_type": CompetitionType.BOTH,
        "players_on_field": 1,
        "min_team_size": 1,
        "max_team_size": 2,
        "max_substitutes": 0,
        "default_match_duration_min": 30,
        "default_buffer_min": 5,
        "default_rest_min": 25,
        "default_format": TournamentFormat.KNOCKOUT,
        "scoring_type": "BADMINTON",
        "scoring_schema": {
            "fields": ["games_a", "games_b", "game_scores"],
            "unit": "games",
        },
        "tie_break_rules": ["points", "game_diff", "point_diff", "head_to_head"],
        "award_templates": ["Champion", "Best Player"],
        "stats": [
            ("points", "Points Won", "INT", True, "DESC"),
            ("games_won", "Games Won", "INT", True, "DESC"),
        ],
    },
    {
        "name": "Table Tennis",
        "icon": "disc",
        "accent_color": "#ec4899",
        "competition_type": CompetitionType.BOTH,
        "players_on_field": 1,
        "min_team_size": 1,
        "max_team_size": 2,
        "max_substitutes": 0,
        "default_match_duration_min": 25,
        "default_buffer_min": 5,
        "default_rest_min": 20,
        "default_format": TournamentFormat.BEST_OF,
        "scoring_type": "TABLE_TENNIS",
        "scoring_schema": {
            "fields": ["games_a", "games_b", "game_scores"],
            "unit": "games",
        },
        "tie_break_rules": ["points", "game_diff", "point_diff", "head_to_head"],
        "award_templates": ["Champion", "Best Player"],
        "stats": [
            ("points", "Points Won", "INT", True, "DESC"),
            ("games_won", "Games Won", "INT", True, "DESC"),
        ],
    },
    {
        "name": "Chess",
        "icon": "crown",
        "accent_color": "#eab308",
        "competition_type": CompetitionType.INDIVIDUAL,
        "players_on_field": 1,
        "min_team_size": 1,
        "max_team_size": 1,
        "max_substitutes": 0,
        "default_match_duration_min": 45,
        "default_buffer_min": 5,
        "default_rest_min": 15,
        "default_format": TournamentFormat.SINGLE_ROUND_ROBIN,
        "scoring_type": "CHESS",
        "scoring_schema": {
            "fields": ["result_code", "points_a", "points_b", "opening"],
            "unit": "pts",
        },
        "tie_break_rules": ["points", "head_to_head", "wins"],
        "award_templates": ["Chess Champion", "Best Tactician"],
        "stats": [
            ("match_points", "Tournament Points", "FLOAT", True, "DESC"),
            ("wins", "Wins", "INT", True, "DESC"),
            ("draws", "Draws", "INT", False, "DESC"),
        ],
    },
    {
        "name": "Tug of War",
        "icon": "anchor",
        "accent_color": "#ef4444",
        "competition_type": CompetitionType.TEAM,
        "players_on_field": 8,
        "min_team_size": 8,
        "max_team_size": 10,
        "max_substitutes": 2,
        "default_match_duration_min": 15,
        "default_buffer_min": 10,
        "default_rest_min": 25,
        "default_format": TournamentFormat.KNOCKOUT,
        "scoring_type": "TUG_OF_WAR",
        "scoring_schema": {
            "fields": ["rounds_a", "rounds_b", "round_winners"],
            "unit": "rounds",
        },
        "tie_break_rules": ["points", "rounds_won", "head_to_head"],
        "award_templates": ["Champions", "Most Valuable Team"],
        "stats": [
            ("rounds_won", "Rounds Won", "INT", True, "DESC"),
        ],
    },
]

DEPARTMENTS_DATA = [
    ("Computer Engineering", "CE", "#38bdf8"),
    ("Civil Engineering", "CIVIL", "#f59e0b"),
    ("Electronics & Comm.", "ECE", "#a855f7"),
    ("Mechanical Engineering", "ME", "#ef4444"),
    ("BCA / Computing", "BCA", "#22c55e"),
    ("BBA / Management", "BBA", "#ec4899"),
]

VENUES_DATA = [
    ("Futsal Court A", "FUT-A", "Futsal Court", "Main Sports Complex", 200, ["Futsal"]),
    ("Cricket Ground", "CRK-1", "Cricket Ground", "South Campus Field", 500, ["Cricket", "Tug of War"]),
    ("Basketball Court", "BB-1", "Basketball Court", "Central Courtyard", 250, ["Basketball"]),
    ("Volleyball Court", "VB-1", "Volleyball Court", "East Wing", 200, ["Volleyball"]),
    ("Indoor Hall (Badminton)", "BAD-1", "Badminton Court", "Indoor Arena", 150, ["Badminton"]),
    ("Table Tennis Hall", "TT-1", "Table Tennis Area", "Student Activity Center", 100, ["Table Tennis"]),
    ("Chess Room", "CHS-1", "Chess Area", "Seminar Hall B", 60, ["Chess"]),
]


class Command(BaseCommand):
    help = "Seed initial SportsWeek Manager sports, stat definitions, departments, venues, tournament, and dev users."

    def handle(self, *args, **options):
        self.stdout.write("Seeding SportsWeek Manager...")

        # 1. Sports & Stat Definitions
        sports_by_name = {}
        for s in SPORTS_DATA:
            stats = s["stats"]
            sport, _ = Sport.objects.update_or_create(
                slug=slugify(s["name"]),
                defaults={
                    "name": s["name"],
                    "icon": s["icon"],
                    "accent_color": s["accent_color"],
                    "competition_type": s["competition_type"],
                    "players_on_field": s["players_on_field"],
                    "min_team_size": s["min_team_size"],
                    "max_team_size": s["max_team_size"],
                    "max_substitutes": s["max_substitutes"],
                    "default_match_duration_min": s["default_match_duration_min"],
                    "default_buffer_min": s["default_buffer_min"],
                    "default_rest_min": s["default_rest_min"],
                    "default_format": s["default_format"],
                    "scoring_type": s["scoring_type"],
                    "scoring_schema": s["scoring_schema"],
                    "tie_break_rules": s["tie_break_rules"],
                    "award_templates": s["award_templates"],
                    "is_active": True,
                },
            )
            sports_by_name[sport.name] = sport
            for idx, (key, label, dtype, is_lb, sort_order) in enumerate(stats):
                StatDefinition.objects.update_or_create(
                    sport=sport,
                    key=key,
                    defaults={
                        "label": label,
                        "data_type": dtype,
                        "is_leaderboard": is_lb,
                        "sort_order": sort_order,
                        "display_order": idx,
                    },
                )

        # 2. Departments
        for name, code, color in DEPARTMENTS_DATA:
            Department.objects.update_or_create(code=code, defaults={"name": name, "color": color, "is_active": True})

        # 3. Venues
        for name, code, vtype, loc, cap, compatible in VENUES_DATA:
            venue, _ = Venue.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "venue_type": vtype,
                    "location": loc,
                    "capacity": cap,
                    "open_time": time(7, 0),
                    "close_time": time(18, 0),
                    "is_active": True,
                },
            )
            venue.compatible_sports.set([sports_by_name[n] for n in compatible if n in sports_by_name])

        # 4. Current Tournament & Ranking Rules
        tournament, _ = Tournament.objects.get_or_create(
            slug="annual-sports-week-2026",
            defaults={
                "name": "Annual Sports Week 2026",
                "year": 2026,
                "college_name": "Your College Name",
                "college_short_name": "ACSW",
                "tagline": "Competing with passion, pride, and sportsmanship",
                "start_date": date(2026, 12, 28),
                "end_date": date(2027, 1, 3),
                "venue_summary": "Main Campus Sports Complex",
                "status": TournamentStatus.ACTIVE,
                "is_current": True,
            },
        )
        RankingRule.objects.get_or_create(
            tournament=tournament,
            defaults={
                "gold_points": 10.0,
                "silver_points": 7.0,
                "bronze_points": 5.0,
                "fourth_points": 3.0,
                "participation_points": 1.0,
                "tie_break_order": ["total_points", "gold", "silver", "bronze"],
            },
        )

        # 5. Default Sport Categories
        for sport in sports_by_name.values():
            SportCategory.objects.get_or_create(
                tournament=tournament,
                sport=sport,
                name=f"{sport.name} (Open)",
                defaults={
                    "category": ParticipantCategory.OPEN,
                    "competition_type": sport.competition_type,
                    "tournament_format": sport.default_format,
                    "match_duration_min": sport.default_match_duration_min,
                    "buffer_min": sport.default_buffer_min,
                    "min_rest_min": sport.default_rest_min,
                    "is_published": True,
                },
            )

        # 6. Dev users (only created if missing; change passwords in production!)
        if not User.objects.filter(username="admin").exists():
            admin = User.objects.create_superuser(
                username="admin",
                email="admin@sportsweek.local",
                password="AdminChangeMe123!",
                role=UserRole.ADMIN,
                first_name="Tournament",
                last_name="Admin",
            )
            self.stdout.write(self.style.WARNING(f"Created dev admin user: {admin.username} (change password before production)"))

        if not User.objects.filter(username="editor").exists():
            editor = User.objects.create_user(
                username="editor",
                email="editor@sportsweek.local",
                password="EditorChangeMe123!",
                role=UserRole.EDITOR,
                first_name="Match",
                last_name="Editor",
            )
            editor.assigned_sports.set(list(sports_by_name.values()))
            self.stdout.write(self.style.WARNING(f"Created dev editor user: {editor.username} (change password before production)"))

        self.stdout.write(self.style.SUCCESS("Seed complete! 8 sports, 6 departments, 7 venues, tournament 2026 ready."))
