"""
Rankings, Standings, Medal Tally & Overall Department Championship Engine.

Mandatory rule: ONLY Admin-APPROVED results may affect official standings,
department rankings, medal tally, or player statistics.
"""

from __future__ import annotations

from collections import defaultdict

from django.db import transaction

from apps.matches.models import Match, MatchStatus
from apps.rankings.models import Award, DepartmentRanking, RankingRule, Standing
from apps.sports.models import SportCategory
from apps.tournaments.models import Tournament


def _extract_numeric_pair(match: Match, p1, p2) -> tuple[float, float]:
    """Extract comparable numeric scores for standing difference calculations."""
    sd = match.official_score_data or {}
    st = match.sport_category.sport.scoring_type
    if st == "FUTSAL":
        return float(sd.get("goals_a", 0) or 0), float(sd.get("goals_b", 0) or 0)
    if st == "CRICKET":
        return float(sd.get("runs_a", 0) or 0), float(sd.get("runs_b", 0) or 0)
    if st == "BASKETBALL":
        return float(sd.get("points_a", 0) or 0), float(sd.get("points_b", 0) or 0)
    if st == "VOLLEYBALL":
        return float(sd.get("sets_a", 0) or 0), float(sd.get("sets_b", 0) or 0)
    if st in ("BADMINTON", "TABLE_TENNIS"):
        return float(sd.get("games_a", 0) or 0), float(sd.get("games_b", 0) or 0)
    if st == "CHESS":
        return float(sd.get("points_a", 0) or 0), float(sd.get("points_b", 0) or 0)
    if st == "TUG_OF_WAR":
        return float(sd.get("rounds_a", 0) or 0), float(sd.get("rounds_b", 0) or 0)
    return float(sd.get("score_a", p1.numeric_score or 0) or 0), float(sd.get("score_b", p2.numeric_score or 0) or 0)


def recalculate_category_standings(sport_category: SportCategory) -> list[Standing]:
    """Recompute all standings for a SportCategory strictly from APPROVED matches."""
    with transaction.atomic():
        Standing.objects.filter(sport_category=sport_category).delete()

        approved_matches = (
            Match.objects.filter(
                sport_category=sport_category,
                status=MatchStatus.APPROVED,
                is_bye=False,
            )
            .prefetch_related("participants__registration")
        )

        # Group key -> reg_id -> stats dict
        buckets: dict[tuple, dict] = defaultdict(lambda: defaultdict(lambda: {
            "played": 0, "won": 0, "drawn": 0, "lost": 0, "scored": 0.0, "conceded": 0.0, "points": 0.0
        }))

        win_pts = sport_category.win_points
        draw_pts = sport_category.draw_points
        loss_pts = sport_category.loss_points

        for m in approved_matches:
            parts = list(m.participants.order_by("slot"))
            if len(parts) < 2 or not parts[0].registration_id or not parts[1].registration_id:
                continue
            p1, p2 = parts[0], parts[1]
            r1_id, r2_id = p1.registration_id, p2.registration_id
            s1, s2 = _extract_numeric_pair(m, p1, p2)
            gkey = m.group_id

            st1 = buckets[gkey][r1_id]
            st2 = buckets[gkey][r2_id]
            st1["played"] += 1
            st2["played"] += 1
            st1["scored"] += s1
            st1["conceded"] += s2
            st2["scored"] += s2
            st2["conceded"] += s1

            if m.is_draw or m.official_winner_id is None:
                st1["drawn"] += 1
                st2["drawn"] += 1
                st1["points"] += draw_pts
                st2["points"] += draw_pts
            elif m.official_winner_id == r1_id:
                st1["won"] += 1
                st2["lost"] += 1
                st1["points"] += win_pts
                st2["points"] += loss_pts
            elif m.official_winner_id == r2_id:
                st2["won"] += 1
                st1["lost"] += 1
                st2["points"] += win_pts
                st1["points"] += loss_pts

        created: list[Standing] = []
        for group_id, reg_map in buckets.items():
            rows = []
            for reg_id, stats in reg_map.items():
                diff = round(stats["scored"] - stats["conceded"], 2)
                rows.append((reg_id, stats, diff))
            rows.sort(key=lambda x: (-x[1]["points"], -x[2], -x[1]["scored"], -x[1]["won"]))
            for rank_idx, (reg_id, stats, diff) in enumerate(rows, start=1):
                created.append(
                    Standing.objects.create(
                        sport_category=sport_category,
                        group_id=group_id,
                        registration_id=reg_id,
                        played=stats["played"],
                        won=stats["won"],
                        drawn=stats["drawn"],
                        lost=stats["lost"],
                        scored=stats["scored"],
                        conceded=stats["conceded"],
                        difference=diff,
                        points=stats["points"],
                        rank=rank_idx,
                    )
                )
        return created


def recalculate_department_rankings(tournament: Tournament) -> list[DepartmentRanking]:
    """
    Recompute overall annual department championship table from official Awards
    using the tournament's configurable RankingRule (never hardcoded).
    """
    rule, _ = RankingRule.objects.get_or_create(tournament=tournament)

    with transaction.atomic():
        DepartmentRanking.objects.filter(tournament=tournament).delete()

        dept_stats: dict = defaultdict(lambda: {
            "gold": 0, "silver": 0, "bronze": 0, "fourth": 0, "total_points": 0.0
        })

        awards = Award.objects.filter(
            tournament=tournament,
            award_type__in=["GOLD", "SILVER", "BRONZE", "FOURTH"],
        ).select_related("department", "team__department", "participant__department")

        for a in awards:
            dept_id = a.department_id
            if not dept_id and a.team_id:
                dept_id = a.team.department_id
            if not dept_id and a.participant_id:
                dept_id = a.participant.department_id
            if not dept_id:
                continue

            ds = dept_stats[dept_id]
            if a.award_type == "GOLD":
                ds["gold"] += 1
                ds["total_points"] += rule.gold_points
            elif a.award_type == "SILVER":
                ds["silver"] += 1
                ds["total_points"] += rule.silver_points
            elif a.award_type == "BRONZE":
                ds["bronze"] += 1
                ds["total_points"] += rule.bronze_points
            elif a.award_type == "FOURTH":
                ds["fourth"] += 1
                ds["total_points"] += rule.fourth_points

        if rule.match_win_bonus:
            won_matches = Match.objects.filter(
                tournament=tournament,
                status=MatchStatus.APPROVED,
                is_bye=False,
                official_winner__isnull=False,
            ).select_related("official_winner__team", "official_winner__participant")
            for m in won_matches:
                reg = m.official_winner
                did = reg.team.department_id if reg.team_id else (reg.participant.department_id if reg.participant_id else None)
                if did:
                    dept_stats[did]["total_points"] += rule.match_win_bonus

        rows = list(dept_stats.items())
        tie_order = rule.tie_break_order or ["total_points", "gold", "silver", "bronze"]

        def _sort_key(item):
            _, s = item
            return tuple(-float(s.get(k, 0)) for k in tie_order)

        rows.sort(key=_sort_key)

        created = []
        for idx, (dept_id, s) in enumerate(rows, start=1):
            created.append(
                DepartmentRanking.objects.create(
                    tournament=tournament,
                    department_id=dept_id,
                    gold=s["gold"],
                    silver=s["silver"],
                    bronze=s["bronze"],
                    fourth=s["fourth"],
                    total_medals=s["gold"] + s["silver"] + s["bronze"],
                    total_points=round(s["total_points"], 2),
                    rank=idx,
                )
            )
        return created
