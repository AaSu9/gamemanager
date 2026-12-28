"""
Match lifecycle, sport-specific result submission, Admin approval/rejection,
and auditable post-approval correction services.
"""

from __future__ import annotations

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.core.services import emit_realtime_event, record_audit
from apps.matches.models import (
    Match,
    MatchParticipant,
    MatchStatus,
    MatchStatusHistory,
    PlayerStat,
    ResultApproval,
    ResultSubmission,
    SubmissionStatus,
)
from apps.notifications.models import Notification
from apps.rankings.services import (
    recalculate_category_standings,
    recalculate_department_rankings,
)


def _format_score_displays(scoring_type: str, score_data: dict) -> tuple[str, str, float | None, float | None]:
    if scoring_type == "FUTSAL":
        ga, gb = score_data.get("goals_a", 0), score_data.get("goals_b", 0)
        return str(ga), str(gb), float(ga or 0), float(gb or 0)
    if scoring_type == "CRICKET":
        ra, wa, oa = score_data.get("runs_a", 0), score_data.get("wickets_a", 0), score_data.get("overs_a", 0)
        rb, wb, ob = score_data.get("runs_b", 0), score_data.get("wickets_b", 0), score_data.get("overs_b", 0)
        return f"{ra}/{wa} ({oa})", f"{rb}/{wb} ({ob})", float(ra or 0), float(rb or 0)
    if scoring_type == "BASKETBALL":
        pa, pb = score_data.get("points_a", 0), score_data.get("points_b", 0)
        return str(pa), str(pb), float(pa or 0), float(pb or 0)
    if scoring_type == "VOLLEYBALL":
        sa, sb = score_data.get("sets_a", 0), score_data.get("sets_b", 0)
        return str(sa), str(sb), float(sa or 0), float(sb or 0)
    if scoring_type in ("BADMINTON", "TABLE_TENNIS"):
        ga, gb = score_data.get("games_a", 0), score_data.get("games_b", 0)
        return str(ga), str(gb), float(ga or 0), float(gb or 0)
    if scoring_type == "CHESS":
        pa, pb = score_data.get("points_a", 0), score_data.get("points_b", 0)
        return str(pa), str(pb), float(pa or 0), float(pb or 0)
    if scoring_type == "TUG_OF_WAR":
        ra, rb = score_data.get("rounds_a", 0), score_data.get("rounds_b", 0)
        return str(ra), str(rb), float(ra or 0), float(rb or 0)
    sa, sb = score_data.get("score_a", 0), score_data.get("score_b", 0)
    return str(sa), str(sb), float(sa or 0), float(sb or 0)


def update_live_score(*, match: Match, score_data: dict, user, request=None) -> Match:
    """Update live score preview (does NOT modify official standings until approved)."""
    scoring_type = match.sport_category.sport.scoring_type
    da, db, na, nb = _format_score_displays(scoring_type, score_data)
    with transaction.atomic():
        old_status = match.status
        match.live_score_data = score_data
        if match.status in (MatchStatus.UPCOMING, MatchStatus.SCHEDULED, MatchStatus.READY):
            match.status = MatchStatus.LIVE
            MatchStatusHistory.objects.create(
                match=match,
                old_status=old_status,
                new_status=MatchStatus.LIVE,
                changed_by=user,
                reason="Live score updated",
            )
        match.sync_version += 1
        match.save(update_fields=["live_score_data", "status", "sync_version", "updated_at"])
        MatchParticipant.objects.filter(match=match, slot=1).update(score_display=da, numeric_score=na)
        MatchParticipant.objects.filter(match=match, slot=2).update(score_display=db, numeric_score=nb)

    emit_realtime_event(
        event_type="LIVE_SCORE_UPDATED",
        tournament_id=match.tournament_id,
        entity_type="Match",
        entity_id=match.id,
        payload={
            "match_id": str(match.id),
            "match_code": match.match_code,
            "status": match.status,
            "score_display_a": da,
            "score_display_b": db,
            "live_score_data": score_data,
            "sync_version": match.sync_version,
        },
    )
    return match


def review_result_submission(
    *,
    submission: ResultSubmission,
    reviewer,
    decision: str,
    remarks: str = "",
    request=None,
) -> ResultSubmission:
    """
    Admin reviews a PENDING result submission.
    - Editors CANNOT approve their own submissions.
    - REJECTED leaves official standings & match result untouched.
    - APPROVED updates official result, player stats, knockout progression,
      standings, department rankings, and emits real-time event.
    """
    if decision not in ("APPROVED", "REJECTED"):
        raise ValidationError("Decision must be APPROVED or REJECTED.")
    if not (reviewer.role == UserRole.ADMIN or reviewer.is_superuser):
        raise PermissionDenied("Only Admin users can approve or reject results.")
    if submission.submitted_by_id == reviewer.id and reviewer.role != UserRole.ADMIN:
        raise PermissionDenied("Editors cannot approve their own submitted results.")
    if submission.status != SubmissionStatus.PENDING:
        raise ValidationError(f"Only PENDING submissions can be reviewed (current: {submission.status}).")

    with transaction.atomic():
        sub = ResultSubmission.objects.select_for_update().select_related("match__sport_category__sport").get(id=submission.id)
        match = Match.objects.select_for_update().get(id=sub.match_id)

        if decision == "REJECTED":
            sub.status = SubmissionStatus.REJECTED
            sub.save(update_fields=["status", "updated_at"])
            ResultApproval.objects.create(
                submission=sub, decision="REJECTED", reviewed_by=reviewer, remarks=remarks
            )
            Notification.objects.create(
                recipient=sub.submitted_by,
                tournament=match.tournament,
                category="REJECTION",
                title=f"Result rejected: {match.match_code}",
                message=remarks or "Please review and resubmit the match result.",
            )
            record_audit(
                actor=reviewer,
                action="RESULT_REJECTED",
                entity_type="ResultSubmission",
                entity_id=sub.id,
                summary=f"Rejected result for {match.match_code}: {remarks}",
                request=request,
            )
            return sub

        # APPROVED path — supersede any previous approved result (correction workflow)
        previous_approved = ResultSubmission.objects.filter(
            match=match, status=SubmissionStatus.APPROVED
        ).exclude(id=sub.id)
        if previous_approved.exists():
            previous_approved.update(status=SubmissionStatus.SUPERSEDED)

        sub.status = SubmissionStatus.APPROVED
        sub.save(update_fields=["status", "updated_at"])
        ResultApproval.objects.create(
            submission=sub, decision="APPROVED", reviewed_by=reviewer, remarks=remarks
        )

        # Update match official state
        old_status = match.status
        match.official_score_data = sub.score_data
        match.live_score_data = sub.score_data
        match.official_winner = sub.winner
        match.is_draw = sub.is_draw
        match.status = MatchStatus.APPROVED
        match.sync_version += 1
        match.save(
            update_fields=[
                "official_score_data",
                "live_score_data",
                "official_winner",
                "is_draw",
                "status",
                "sync_version",
                "updated_at",
            ]
        )
        MatchStatusHistory.objects.create(
            match=match,
            old_status=old_status,
            new_status=MatchStatus.APPROVED,
            changed_by=reviewer,
            reason=f"Result approved{' (correction)' if sub.is_correction else ''}: {remarks}",
        )

        # Update MatchParticipant displays and winner flags
        da, db, na, nb = _format_score_displays(sub.scoring_type, sub.score_data)
        p1 = MatchParticipant.objects.filter(match=match, slot=1).first()
        p2 = MatchParticipant.objects.filter(match=match, slot=2).first()
        if p1:
            p1.score_display = da
            p1.numeric_score = na
            p1.is_winner = bool(sub.winner_id and p1.registration_id == sub.winner_id)
            p1.save(update_fields=["score_display", "numeric_score", "is_winner"])
        if p2:
            p2.score_display = db
            p2.numeric_score = nb
            p2.is_winner = bool(sub.winner_id and p2.registration_id == sub.winner_id)
            p2.save(update_fields=["score_display", "numeric_score", "is_winner"])

        # Advance winner in knockout bracket if applicable
        if match.next_match_id and match.next_slot and sub.winner_id:
            MatchParticipant.objects.filter(
                match_id=match.next_match_id,
                slot=match.next_slot,
            ).update(registration_id=sub.winner_id, placeholder_label="")

        # Rebuild official player stats for this match
        PlayerStat.objects.filter(match=match).delete()
        for ps in sub.player_stats_data or []:
            pid = ps.get("participant_id")
            key = ps.get("stat_key")
            val = ps.get("value")
            if pid and key is not None and val is not None:
                PlayerStat.objects.update_or_create(
                    match=match,
                    participant_id=pid,
                    stat_key=key,
                    defaults={
                        "tournament": match.tournament,
                        "sport": match.sport_category.sport,
                        "team_id": ps.get("team_id") or None,
                        "value": float(val),
                    },
                )

        # Recalculate official standings & department rankings
        recalculate_category_standings(match.sport_category)
        recalculate_department_rankings(match.tournament)

        Notification.objects.create(
            recipient=sub.submitted_by,
            tournament=match.tournament,
            category="APPROVAL",
            title=f"Result approved: {match.match_code}",
            message=remarks or "Official rankings and standings have been updated.",
        )
        record_audit(
            actor=reviewer,
            action="RESULT_CORRECTION_APPROVED" if sub.is_correction else "RESULT_APPROVED",
            entity_type="ResultSubmission",
            entity_id=sub.id,
            summary=f"Approved result for {match.match_code}. Standings recalculated.",
            request=request,
        )

    emit_realtime_event(
        event_type="RESULT_APPROVED",
        tournament_id=match.tournament_id,
        entity_type="Match",
        entity_id=match.id,
        payload={
            "match_id": str(match.id),
            "match_code": match.match_code,
            "status": match.status,
            "winner_id": str(match.official_winner_id) if match.official_winner_id else None,
            "sync_version": match.sync_version,
        },
    )
    return sub
