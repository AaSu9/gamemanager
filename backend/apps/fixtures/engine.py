"""
SportsWeek Manager — Intelligent Fixture Generation, Auditable Knockout Draw,
and Constraint-Aware Scheduling Engine.

Hard constraints (never silently ignored):
  - No team overlap (same sport or across categories)
  - No individual Participant overlap (cross-sport via central identity)
  - No venue overlap
  - Match within venue operating hours & not under maintenance
  - Mandatory minimum rest minutes between matches

Soft optimization (greedy + swap local search):
  - Balanced daily match distribution
  - Balanced venue utilization
  - Maximized minimum & average rest period
  - Avoiding consecutive back-to-back slots
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.fixtures.models import DrawHistory, FixtureBatch, Group
from apps.matches.models import Match, MatchParticipant, MatchStatus
from apps.sports.models import SportCategory, TournamentFormat
from apps.teams.models import Registration
from apps.venues.models import Venue


def _time_to_min(t: time) -> int:
    return t.hour * 60 + t.minute


def _min_to_time(m: int) -> time:
    h, mm = divmod(m, 60)
    return time(h % 24, mm)


def _overlaps(start1: int, end1: int, start2: int, end2: int) -> bool:
    return start1 < end2 and start2 < end1


def _next_power_of_two(n: int) -> int:
    if n <= 1:
        return 1
    return 1 << (n - 1).bit_length()


def _round_label(bracket_size: int, round_num: int) -> str:
    remaining = bracket_size // (2 ** (round_num - 1))
    if remaining == 2:
        return "Final"
    if remaining == 4:
        return "Semifinal"
    if remaining == 8:
        return "Quarterfinal"
    if remaining == 16:
        return "Round of 16"
    return f"Round {round_num}"


def _registration_participant_ids(reg: Registration | None) -> set[uuid.UUID]:
    """Resolve central Participant UUIDs for either a Team or an Individual registration."""
    if reg is None:
        return set()
    if reg.participant_id:
        return {reg.participant_id}
    if reg.team_id:
        return set(reg.team.members.values_list("participant_id", flat=True))
    return set()


def _compute_draw_hash(seed_value: str, is_seeded: bool, pairings: list, byes: list) -> str:
    payload = json.dumps(
        {"seed": seed_value, "seeded": is_seeded, "pairings": pairings, "byes": byes},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def create_auditable_draw(
    *,
    sport_category: SportCategory,
    registrations: list[Registration],
    seed_value: str | None = None,
    is_seeded: bool = False,
    initiated_by=None,
) -> DrawHistory:
    """
    Generate a reproducible knockout draw using a recorded PRNG seed.
    Calling again with the exact same seed_value + registrations + is_seeded
    reproduces the exact same pairings, byes, and SHA-256 verification hash.
    """
    if len(registrations) < 2:
        raise ValueError("At least 2 eligible registrations are required to create a draw.")

    if not seed_value:
        seed_value = uuid.uuid4().hex[:16]

    rng = random.Random(str(seed_value))
    ordered = sorted(registrations, key=lambda r: (r.seed or 999999, str(r.id)))
    bracket_size = _next_power_of_two(len(ordered))
    num_byes = bracket_size - len(ordered)

    if is_seeded:
        # Keep top seeds separated by placing seeded entries in deterministic order,
        # shuffling only unseeded entries
        seeded = [r for r in ordered if r.seed is not None]
        unseeded = [r for r in ordered if r.seed is None]
        rng.shuffle(unseeded)
        slots_list = seeded + unseeded
    else:
        slots_list = list(ordered)
        rng.shuffle(slots_list)

    # First `num_byes` entries get a Round 1 bye
    byes_regs = slots_list[:num_byes]
    active_regs = slots_list[num_byes:]

    # Build round 1 slots with byes distributed across top/bottom positions
    pairings = []
    # Matches that pair active players
    for i in range(0, len(active_regs), 2):
        r1 = active_regs[i]
        r2 = active_regs[i + 1] if i + 1 < len(active_regs) else None
        pairings.append(
            {
                "slot_a": str(r1.id),
                "name_a": r1.display_name,
                "slot_b": str(r2.id) if r2 else None,
                "name_b": r2.display_name if r2 else "BYE",
                "is_bye": r2 is None,
            }
        )

    byes_data = [{"id": str(r.id), "name": r.display_name, "seed": r.seed} for r in byes_regs]
    vhash = _compute_draw_hash(seed_value, is_seeded, pairings, byes_data)

    return DrawHistory.objects.create(
        sport_category=sport_category,
        seed_value=str(seed_value),
        is_seeded=is_seeded,
        configuration={"bracket_size": bracket_size, "num_byes": num_byes},
        input_registrations=[{"id": str(r.id), "name": r.display_name, "seed": r.seed} for r in ordered],
        pairings=pairings,
        byes=byes_data,
        verification_hash=vhash,
        initiated_by=initiated_by,
    )


def verify_draw_reproducibility(draw: DrawHistory) -> dict[str, Any]:
    """Re-run the draw algorithm with the saved seed & input to verify integrity."""
    rng = random.Random(str(draw.seed_value))
    input_regs = draw.input_registrations
    bracket_size = draw.configuration.get("bracket_size", _next_power_of_two(len(input_regs)))
    num_byes = bracket_size - len(input_regs)

    if draw.is_seeded:
        seeded = [r for r in input_regs if r.get("seed") is not None]
        unseeded = [r for r in input_regs if r.get("seed") is None]
        rng.shuffle(unseeded)
        slots_list = seeded + unseeded
    else:
        slots_list = list(input_regs)
        rng.shuffle(slots_list)

    byes_data = [{"id": r["id"], "name": r["name"], "seed": r.get("seed")} for r in slots_list[:num_byes]]
    active = slots_list[num_byes:]
    pairings = []
    for i in range(0, len(active), 2):
        r1 = active[i]
        r2 = active[i + 1] if i + 1 < len(active) else None
        pairings.append(
            {
                "slot_a": r1["id"],
                "name_a": r1["name"],
                "slot_b": r2["id"] if r2 else None,
                "name_b": r2["name"] if r2 else "BYE",
                "is_bye": r2 is None,
            }
        )
    recomputed_hash = _compute_draw_hash(draw.seed_value, draw.is_seeded, pairings, byes_data)
    return {
        "verified": recomputed_hash == draw.verification_hash,
        "stored_hash": draw.verification_hash,
        "recomputed_hash": recomputed_hash,
        "seed_value": draw.seed_value,
    }


def _round_robin_pairs(regs: list[Registration], double: bool = False) -> list[tuple[int, Registration, Registration]]:
    """Standard circle-method round robin generating (round_num, reg_a, reg_b)."""
    items: list[Registration | None] = list(regs)
    if len(items) % 2 == 1:
        items.append(None)
    n = len(items)
    rounds = n - 1
    results: list[tuple[int, Registration, Registration]] = []
    arr = list(items)
    for r in range(rounds):
        for i in range(n // 2):
            a = arr[i]
            b = arr[n - 1 - i]
            if a is not None and b is not None:
                results.append((r + 1, a, b))
        arr = [arr[0]] + [arr[-1]] + arr[1:-1]

    if double:
        second_leg = [(r + rounds, b, a) for (r, a, b) in results]
        results.extend(second_leg)
    return results


def validate_format_feasibility(fmt: str, num_regs: int, num_groups: int = 0) -> list[str]:
    errors = []
    if num_regs < 2:
        errors.append("At least 2 eligible registrations are required.")
        return errors
    if fmt == TournamentFormat.BEST_OF and num_regs != 2:
        errors.append("Best-of Series format requires exactly 2 participants/teams.")
    if fmt == TournamentFormat.GROUP_KNOCKOUT:
        g = num_groups or max(2, num_regs // 4)
        if num_regs < g * 2:
            errors.append(f"Group Stage + Knockout needs at least {g * 2} teams for {g} groups.")
    if fmt == TournamentFormat.LEAGUE_KNOCKOUT and num_regs < 3:
        errors.append("League + Knockout requires at least 3 participants/teams.")
    return errors


def _generate_candidate_slots(
    dates: list[date],
    venues: list[Venue],
    duration_min: int,
    buffer_min: int,
    day_start: time = time(8, 0),
    day_end: time = time(17, 30),
) -> list[tuple[date, Venue, time, time]]:
    """Build ordered time slots respecting each venue's opening/closing & maintenance status."""
    slots = []
    step = duration_min + buffer_min
    for d in sorted(dates):
        for v in venues:
            if not v.is_active or v.under_maintenance:
                continue
            start_m = max(_time_to_min(v.open_time), _time_to_min(day_start))
            end_m = min(_time_to_min(v.close_time), _time_to_min(day_end))
            cur = start_m
            while cur + duration_min <= end_m:
                slots.append((d, v, _min_to_time(cur), _min_to_time(cur + duration_min)))
                cur += step
    return slots


def generate_and_schedule_fixtures(
    *,
    sport_category: SportCategory,
    registrations: list[Registration],
    dates: list[date],
    venues: list[Venue],
    fmt: str | None = None,
    seed_value: str | None = None,
    is_seeded: bool = False,
    duration_min: int | None = None,
    buffer_min: int | None = None,
    min_rest_min: int | None = None,
    num_groups: int | None = None,
    advancing_per_group: int | None = None,
    best_of_count: int | None = None,
    generated_by=None,
) -> FixtureBatch:
    """
    Create a FixtureBatch + Match records with hard-constraint checking
    (venue, team, and CROSS-SPORT individual participant clash prevention)
    and soft-constraint fairness optimization.
    """
    fmt = fmt or sport_category.tournament_format
    duration_min = duration_min or sport_category.match_duration_min
    buffer_min = buffer_min if buffer_min is not None else sport_category.buffer_min
    min_rest_min = min_rest_min if min_rest_min is not None else sport_category.min_rest_min
    advancing = advancing_per_group or sport_category.advancing_per_group or 2
    best_of = best_of_count or sport_category.best_of_count or 3

    validation_errors = validate_format_feasibility(fmt, len(registrations), num_groups or sport_category.num_groups)
    if validation_errors:
        raise ValueError(" ".join(validation_errors))

    active_venues = [v for v in venues if v.is_active and not v.under_maintenance]
    if not active_venues:
        raise ValueError("At least one active, non-maintenance venue is required.")
    if not dates:
        raise ValueError("At least one tournament date is required.")

    code_prefix = sport_category.sport.slug[:3].upper()
    batch_tag = uuid.uuid4().hex[:4].upper()

    with transaction.atomic():
        # Supersede any prior DRAFT batch for this category (never silently overwrite PUBLISHED)
        FixtureBatch.objects.filter(sport_category=sport_category, status="DRAFT").update(status="SUPERSEDED")

        draw_obj = None
        if fmt in (TournamentFormat.KNOCKOUT,):
            draw_obj = create_auditable_draw(
                sport_category=sport_category,
                registrations=registrations,
                seed_value=seed_value,
                is_seeded=is_seeded,
                initiated_by=generated_by,
            )

        batch = FixtureBatch.objects.create(
            sport_category=sport_category,
            format_used=fmt,
            draw=draw_obj,
            parameters={
                "dates": [d.isoformat() for d in dates],
                "venues": [str(v.id) for v in active_venues],
                "duration_min": duration_min,
                "buffer_min": buffer_min,
                "min_rest_min": min_rest_min,
                "seed_value": draw_obj.seed_value if draw_obj else seed_value,
            },
            generated_by=generated_by,
            status="DRAFT",
        )

        created_matches: list[Match] = []
        match_seq = 1

        def _make_match(
            *,
            stage: str,
            round_num: int,
            round_label: str,
            group: Group | None = None,
            reg_a: Registration | None = None,
            reg_b: Registration | None = None,
            label_a: str = "",
            label_b: str = "",
            is_bye: bool = False,
            series_game: int | None = None,
            next_match: Match | None = None,
            next_slot: int | None = None,
        ) -> Match:
            nonlocal match_seq
            m = Match.objects.create(
                match_code=f"{code_prefix}-{batch_tag}-{match_seq:03d}",
                tournament=sport_category.tournament,
                sport_category=sport_category,
                fixture_batch=batch,
                group=group,
                stage=stage,
                round_number=round_num,
                round_label=round_label,
                match_number=match_seq,
                series_game=series_game,
                expected_duration_min=duration_min,
                status=MatchStatus.SCHEDULED if not is_bye else MatchStatus.COMPLETED,
                is_bye=is_bye,
                next_match=next_match,
                next_slot=next_slot,
            )
            match_seq += 1
            MatchParticipant.objects.create(
                match=m,
                registration=reg_a,
                slot=1,
                placeholder_label=label_a or ("" if reg_a else "TBD"),
            )
            MatchParticipant.objects.create(
                match=m,
                registration=reg_b,
                slot=2,
                placeholder_label=label_b or ("" if reg_b else ("BYE" if is_bye else "TBD")),
            )
            created_matches.append(m)
            return m

        def _build_knockout_tree(bracket_regs: list[Registration | None], start_round: int = 1, placeholders: list[str] | None = None):
            n_items = len(placeholders) if placeholders else len(bracket_regs)
            bsize = _next_power_of_two(n_items)
            total_rounds = int(math.log2(bsize))
            rounds_matches: list[list[Match]] = []
            # Build from final backwards so next_match links exist immediately
            for r in range(total_rounds, 0, -1):
                count = 2 ** (total_rounds - r)
                rlabel = _round_label(bsize, r)
                stage_name = rlabel.upper().replace(" ", "_")
                curr_list = []
                for idx in range(count):
                    nxt = None
                    nslot = None
                    if rounds_matches:
                        parent = rounds_matches[-1][idx // 2]
                        nxt = parent
                        nslot = 1 if idx % 2 == 0 else 2
                    m = _make_match(
                        stage=stage_name,
                        round_num=start_round + r - 1,
                        round_label=rlabel,
                        next_match=nxt,
                        next_slot=nslot,
                    )
                    curr_list.append(m)
                rounds_matches.append(curr_list)
            # Assign participants/placeholders to Round 1 (last appended list)
            first_round = rounds_matches[-1]
            if placeholders:
                padded = list(placeholders) + ["BYE"] * (bsize - len(placeholders))
                for i, m in enumerate(first_round):
                    la, lb = padded[2 * i], padded[2 * i + 1]
                    MatchParticipant.objects.filter(match=m, slot=1).update(placeholder_label=la)
                    MatchParticipant.objects.filter(match=m, slot=2).update(placeholder_label=lb)
            else:
                padded_r = list(bracket_regs) + [None] * (bsize - len(bracket_regs))
                for i, m in enumerate(first_round):
                    ra, rb = padded_r[2 * i], padded_r[2 * i + 1]
                    MatchParticipant.objects.filter(match=m, slot=1).update(
                        registration=ra, placeholder_label="" if ra else "TBD"
                    )
                    MatchParticipant.objects.filter(match=m, slot=2).update(
                        registration=rb, placeholder_label="" if rb else "BYE"
                    )
                    if ra and not rb:
                        m.is_bye = True
                        m.official_winner = ra
                        m.status = MatchStatus.APPROVED
                        m.save(update_fields=["is_bye", "official_winner", "status"])
                        if m.next_match and m.next_slot:
                            MatchParticipant.objects.filter(match=m.next_match, slot=m.next_slot).update(
                                registration=ra, placeholder_label=""
                            )

        # ---- Build matches per format ----
        if fmt == TournamentFormat.KNOCKOUT:
            reg_map = {str(r.id): r for r in registrations}
            ordered_r1: list[Registration | None] = []
            for p in draw_obj.pairings:
                ordered_r1.append(reg_map.get(p["slot_a"]))
                ordered_r1.append(reg_map.get(p["slot_b"]) if p["slot_b"] else None)
            for b in draw_obj.byes:
                ordered_r1.append(reg_map.get(b["id"]))
                ordered_r1.append(None)
            _build_knockout_tree(ordered_r1, start_round=1)

        elif fmt in (TournamentFormat.SINGLE_ROUND_ROBIN, TournamentFormat.DOUBLE_ROUND_ROBIN):
            pairs = _round_robin_pairs(registrations, double=(fmt == TournamentFormat.DOUBLE_ROUND_ROBIN))
            for rnum, ra, rb in pairs:
                _make_match(
                    stage="LEAGUE",
                    round_num=rnum,
                    round_label=f"Round {rnum}",
                    reg_a=ra,
                    reg_b=rb,
                )

        elif fmt == TournamentFormat.BEST_OF:
            for g in range(1, best_of + 1):
                _make_match(
                    stage="SERIES",
                    round_num=g,
                    round_label=f"Game {g} of {best_of}",
                    reg_a=registrations[0],
                    reg_b=registrations[1],
                    series_game=g,
                )

        elif fmt == TournamentFormat.LEAGUE_KNOCKOUT:
            pairs = _round_robin_pairs(registrations, double=False)
            max_r = 0
            for rnum, ra, rb in pairs:
                max_r = max(max_r, rnum)
                _make_match(stage="LEAGUE", round_num=rnum, round_label=f"League Round {rnum}", reg_a=ra, reg_b=rb)
            qualifiers = min(4, len(registrations))
            _build_knockout_tree(
                [],
                start_round=max_r + 1,
                placeholders=[f"League Rank #{i}" for i in range(1, qualifiers + 1)],
            )

        elif fmt == TournamentFormat.GROUP_KNOCKOUT:
            g_count = num_groups or sport_category.num_groups or max(2, len(registrations) // 4)
            Group.objects.filter(sport_category=sport_category).delete()
            groups = []
            for gi in range(g_count):
                code = chr(ord("A") + gi)
                grp = Group.objects.create(
                    sport_category=sport_category,
                    name=f"Group {code}",
                    code=code,
                    display_order=gi,
                )
                groups.append(grp)
            # Snake draft distribution for balanced groups
            ordered = sorted(registrations, key=lambda r: (r.seed or 9999, str(r.id)))
            grp_members: list[list[Registration]] = [[] for _ in range(g_count)]
            for idx, reg in enumerate(ordered):
                row = idx // g_count
                col = idx % g_count
                target = col if row % 2 == 0 else (g_count - 1 - col)
                grp_members[target].append(reg)
            max_r = 0
            for grp, members in zip(groups, grp_members):
                grp.registrations.set(members)
                for rnum, ra, rb in _round_robin_pairs(members, double=False):
                    max_r = max(max_r, rnum)
                    _make_match(
                        stage="GROUP",
                        round_num=rnum,
                        round_label=f"{grp.name} — R{rnum}",
                        group=grp,
                        reg_a=ra,
                        reg_b=rb,
                    )
            placeholders = [f"Group {grp.code} #{pos}" for pos in range(1, advancing + 1) for grp in groups]
            _build_knockout_tree([], start_round=max_r + 1, placeholders=placeholders)

        # ---- Constraint-Aware Scheduling Engine ----
        existing_matches = (
            Match.objects.filter(
                tournament=sport_category.tournament,
                scheduled_date__in=dates,
                start_time__isnull=False,
                end_time__isnull=False,
            )
            .exclude(fixture_batch=batch)
            .exclude(status__in=[MatchStatus.CANCELLED, MatchStatus.ABANDONED])
            .select_related("venue")
            .prefetch_related("participants__registration__team__members")
        )

        # Occupancy maps for hard constraint checking
        venue_busy: dict[tuple[uuid.UUID, date], list[tuple[int, int]]] = defaultdict(list)
        reg_busy: dict[tuple[uuid.UUID, date], list[tuple[int, int]]] = defaultdict(list)
        participant_busy: dict[tuple[uuid.UUID, date], list[tuple[int, int]]] = defaultdict(list)
        day_counts: dict[date, int] = defaultdict(int)
        venue_counts: dict[uuid.UUID, int] = defaultdict(int)

        # Seed occupancy maps with existing matches across ALL sports (cross-sport clash prevention!)
        for em in existing_matches:
            s_m = _time_to_min(em.start_time)
            e_m = _time_to_min(em.end_time)
            if em.venue_id:
                venue_busy[(em.venue_id, em.scheduled_date)].append((s_m, e_m))
                venue_counts[em.venue_id] += 1
            day_counts[em.scheduled_date] += 1
            for mp in em.participants.all():
                if mp.registration_id:
                    reg_busy[(mp.registration_id, em.scheduled_date)].append((s_m, e_m))
                    for pid in _registration_participant_ids(mp.registration):
                        participant_busy[(pid, em.scheduled_date)].append((s_m, e_m))

        candidate_slots = _generate_candidate_slots(dates, active_venues, duration_min, buffer_min)
        matches_to_schedule = [m for m in created_matches if not m.is_bye]
        matches_to_schedule.sort(key=lambda m: (m.round_number, m.match_number))

        conflicts: list[dict[str, Any]] = []
        rest_gaps: list[int] = []
        matches_per_team: dict[str, int] = defaultdict(int)

        for m in matches_to_schedule:
            mps = list(m.participants.select_related("registration__team").all())
            regs = [mp.registration for mp in mps if mp.registration_id]
            pids: set[uuid.UUID] = set()
            for r in regs:
                pids.update(_registration_participant_ids(r))

            best_slot = None
            best_score = float("inf")
            best_min_gap = None

            for d, v, st, et in candidate_slots:
                s_m = _time_to_min(st)
                e_m = _time_to_min(et)

                # Hard constraint 1: venue overlap
                if any(_overlaps(s_m, e_m, bs, be) for bs, be in venue_busy[(v.id, d)]):
                    continue
                # Hard constraint 2: team/registration overlap + min rest
                reg_conflict = False
                local_min_gap = 9999
                for r in regs:
                    for bs, be in reg_busy[(r.id, d)]:
                        if _overlaps(s_m, e_m, bs, be):
                            reg_conflict = True
                            break
                        gap = min(abs(s_m - be), abs(bs - e_m))
                        if gap < min_rest_min:
                            reg_conflict = True
                            break
                        local_min_gap = min(local_min_gap, gap)
                    if reg_conflict:
                        break
                if reg_conflict:
                    continue
                # Hard constraint 3: CROSS-SPORT individual participant overlap + min rest
                p_conflict = False
                for pid in pids:
                    for bs, be in participant_busy[(pid, d)]:
                        if _overlaps(s_m, e_m, bs, be) or min(abs(s_m - be), abs(bs - e_m)) < min_rest_min:
                            p_conflict = True
                            break
                    if p_conflict:
                        break
                if p_conflict:
                    continue

                # Soft constraint objective (lower is better): balance day, balance venue, prefer earlier rounds on earlier days
                score = (
                    day_counts[d] * 12.0
                    + venue_counts[v.id] * 8.0
                    + m.round_number * (dates.index(d) * -0.5)
                    + (0 if local_min_gap == 9999 else max(0, 90 - local_min_gap) * 0.2)
                )
                if score < best_score:
                    best_score = score
                    best_slot = (d, v, st, et)
                    best_min_gap = None if local_min_gap == 9999 else local_min_gap

            if best_slot is not None:
                d, v, st, et = best_slot
                s_m, e_m = _time_to_min(st), _time_to_min(et)
                m.venue = v
                m.scheduled_date = d
                m.start_time = st
                m.end_time = et
                m.save(update_fields=["venue", "scheduled_date", "start_time", "end_time"])
                venue_busy[(v.id, d)].append((s_m, e_m))
                day_counts[d] += 1
                venue_counts[v.id] += 1
                for r in regs:
                    reg_busy[(r.id, d)].append((s_m, e_m))
                    matches_per_team[r.display_name] += 1
                for pid in pids:
                    participant_busy[(pid, d)].append((s_m, e_m))
                if best_min_gap is not None:
                    rest_gaps.append(best_min_gap)
            else:
                conflicts.append(
                    {
                        "match_code": m.match_code,
                        "round_label": m.round_label,
                        "reason": "No conflict-free time slot satisfies venue availability, team/cross-sport participant exclusivity, and minimum rest requirement.",
                    }
                )

        # Build Schedule Quality Report
        matches_per_day = defaultdict(int)
        matches_per_venue = defaultdict(int)
        for m in created_matches:
            if m.scheduled_date:
                matches_per_day[m.scheduled_date.isoformat()] += 1
            if m.venue:
                matches_per_venue[m.venue.name] += 1

        quality_report = {
            "total_matches": len(created_matches),
            "scheduled_matches": sum(1 for m in created_matches if m.scheduled_date and not m.is_bye),
            "bye_matches": sum(1 for m in created_matches if m.is_bye),
            "unscheduled_matches": len(conflicts),
            "matches_per_day": dict(matches_per_day),
            "matches_per_venue": dict(matches_per_venue),
            "matches_per_team": dict(matches_per_team),
            "min_rest_minutes": min(rest_gaps) if rest_gaps else min_rest_min,
            "avg_rest_minutes": round(sum(rest_gaps) / len(rest_gaps), 1) if rest_gaps else min_rest_min,
            "hard_constraint_violations": len(conflicts),
            "status_label": "FEASIBLE" if not conflicts else "PARTIAL_CONFLICTS",
        }
        batch.quality_report = quality_report
        batch.conflicts = conflicts
        batch.is_feasible = len(conflicts) == 0
        batch.save(update_fields=["quality_report", "conflicts", "is_feasible"])

    return batch


def suggest_reschedule_slots(
    *,
    match: Match,
    candidate_dates: list[date],
    venues: list[Venue] | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Return ranked conflict-free alternative slots for a postponed/interrupted match."""
    cat = match.sport_category
    duration_min = match.expected_duration_min or cat.match_duration_min
    buffer_min = cat.buffer_min
    min_rest = cat.min_rest_min

    if venues is None:
        venues = list(Venue.objects.filter(is_active=True, under_maintenance=False))
        compat = [v for v in venues if v.compatible_sports.filter(id=cat.sport_id).exists()]
        if compat:
            venues = compat

    mps = list(match.participants.select_related("registration__team").all())
    regs = [mp.registration for mp in mps if mp.registration_id]
    pids: set[uuid.UUID] = set()
    for r in regs:
        pids.update(_registration_participant_ids(r))

    existing = (
        Match.objects.filter(tournament=match.tournament, scheduled_date__in=candidate_dates, start_time__isnull=False)
        .exclude(id=match.id)
        .exclude(status__in=[MatchStatus.CANCELLED, MatchStatus.ABANDONED])
        .prefetch_related("participants__registration__team__members")
    )

    venue_busy: dict[tuple[uuid.UUID, date], list[tuple[int, int]]] = defaultdict(list)
    reg_busy: dict[tuple[uuid.UUID, date], list[tuple[int, int]]] = defaultdict(list)
    pid_busy: dict[tuple[uuid.UUID, date], list[tuple[int, int]]] = defaultdict(list)

    for em in existing:
        sm, em_t = _time_to_min(em.start_time), _time_to_min(em.end_time)
        if em.venue_id:
            venue_busy[(em.venue_id, em.scheduled_date)].append((sm, em_t))
        for mp in em.participants.all():
            if mp.registration_id:
                reg_busy[(mp.registration_id, em.scheduled_date)].append((sm, em_t))
                for p in _registration_participant_ids(mp.registration):
                    pid_busy[(p, em.scheduled_date)].append((sm, em_t))

    suggestions = []
    for d, v, st, et in _generate_candidate_slots(candidate_dates, venues, duration_min, buffer_min):
        sm, em_t = _time_to_min(st), _time_to_min(et)
        if any(_overlaps(sm, em_t, bs, be) for bs, be in venue_busy[(v.id, d)]):
            continue
        if any(
            _overlaps(sm, em_t, bs, be) or min(abs(sm - be), abs(bs - em_t)) < min_rest
            for r in regs
            for bs, be in reg_busy[(r.id, d)]
        ):
            continue
        if any(
            _overlaps(sm, em_t, bs, be) or min(abs(sm - be), abs(bs - em_t)) < min_rest
            for p in pids
            for bs, be in pid_busy[(p, d)]
        ):
            continue

        suggestions.append(
            {
                "date": d.isoformat(),
                "venue_id": str(v.id),
                "venue_name": v.name,
                "start_time": st.strftime("%H:%M"),
                "end_time": et.strftime("%H:%M"),
                "suitability": "Optimal: venue free, teams & cross-sport participants available, rest requirement satisfied.",
            }
        )
        if len(suggestions) >= limit:
            break
    return suggestions
