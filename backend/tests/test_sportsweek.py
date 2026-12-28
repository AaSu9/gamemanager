from datetime import date, time

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.core.models import TournamentEvent
from apps.departments.models import Department
from apps.fixtures.engine import (
    create_auditable_draw,
    generate_and_schedule_fixtures,
    verify_draw_reproducibility,
)
from apps.matches.models import Match, MatchStatus, ResultSubmission, SubmissionStatus
from apps.matches.services import review_result_submission, update_live_score
from apps.notifications.services import build_excel_template, create_logical_backup
from apps.participants.models import Participant
from apps.rankings.models import Award, DepartmentRanking, Standing
from apps.rankings.services import recalculate_department_rankings
from apps.reports.pdf_generator import build_pdf_response
from apps.sports.models import Sport, SportCategory, TournamentFormat
from apps.teams.models import Registration, Team, TeamMember
from apps.tournaments.models import Tournament
from apps.venues.models import Venue


@pytest.fixture
def seeded_db(db):
    call_command("seed_sportsweek")
    tournament = Tournament.objects.get(slug="annual-sports-week-2026")
    admin = User.objects.get(username="admin")
    editor = User.objects.get(username="editor")
    return tournament, admin, editor


def _make_teams(tournament, sport_name, count=4):
    cat = SportCategory.objects.get(tournament=tournament, sport__name=sport_name)
    depts = list(Department.objects.all()[:count])
    regs = []
    for i, d in enumerate(depts):
        team = Team.objects.create(
            code=f"{d.code}-{sport_name[:3].upper()}-{i}",
            name=f"{d.code} {sport_name} Squad",
            tournament=tournament,
            department=d,
            sport_category=cat,
            seed=i + 1,
        )
        reg = Registration.objects.create(
            tournament=tournament, sport_category=cat, team=team, seed=i + 1
        )
        regs.append(reg)
    return cat, regs


def test_dynamic_sport_creation_and_rbac(seeded_db):
    tournament, admin, editor = seeded_db
    client = APIClient()

    # Viewer cannot access private Participants API
    assert client.get("/api/v1/participants/").status_code in (401, 403)
    # Viewer cannot create a sport
    assert client.post("/api/v1/sports/", {"name": "Kabaddi"}, format="json").status_code in (401, 403)

    # Admin can add a dynamic sport without code changes
    client.force_authenticate(user=admin)
    resp = client.post("/api/v1/sports/", {"name": "Kabaddi", "scoring_type": "GENERIC_POINTS"}, format="json")
    assert resp.status_code == 201
    assert Sport.objects.filter(name="Kabaddi").exists()

    # Editor cannot access private participants or backups
    client.force_authenticate(user=editor)
    assert client.get("/api/v1/participants/").status_code == 403
    assert client.get("/api/v1/backups/").status_code == 403


def test_auditable_knockout_draw_reproducibility(seeded_db):
    tournament, admin, _ = seeded_db
    cat, regs = _make_teams(tournament, "Basketball", count=4)
    draw1 = create_auditable_draw(
        sport_category=cat, registrations=regs, seed_value="ACSW-TEST-SEED-42", is_seeded=False, initiated_by=admin
    )
    draw2 = create_auditable_draw(
        sport_category=cat, registrations=regs, seed_value="ACSW-TEST-SEED-42", is_seeded=False, initiated_by=admin
    )
    assert draw1.pairings == draw2.pairings
    assert draw1.verification_hash == draw2.verification_hash
    verification = verify_draw_reproducibility(draw1)
    assert verification["verified"] is True


def test_cross_sport_conflict_detection(seeded_db):
    tournament, admin, _ = seeded_db
    # Create shared student identity across Futsal and Basketball
    ce = Department.objects.get(code="CE")
    star_student = Participant.objects.create(
        student_id="STU-MULTI-01", full_name="Multi Sport Star", department=ce
    )

    fut_cat, fut_regs = _make_teams(tournament, "Futsal", count=4)
    bb_cat, bb_regs = _make_teams(tournament, "Basketball", count=4)
    TeamMember.objects.create(team=fut_regs[0].team, participant=star_student)
    TeamMember.objects.create(team=bb_regs[0].team, participant=star_student)

    day = [tournament.start_date]
    fut_venue = Venue.objects.get(code="FUT-A")
    bb_venue = Venue.objects.get(code="BB-1")

    batch1 = generate_and_schedule_fixtures(
        sport_category=fut_cat,
        registrations=fut_regs,
        dates=day,
        venues=[fut_venue],
        fmt=TournamentFormat.SINGLE_ROUND_ROBIN,
        generated_by=admin,
    )
    batch2 = generate_and_schedule_fixtures(
        sport_category=bb_cat,
        registrations=bb_regs,
        dates=day,
        venues=[bb_venue],
        fmt=TournamentFormat.SINGLE_ROUND_ROBIN,
        generated_by=admin,
    )
    assert batch1.is_feasible is True
    assert batch2.is_feasible is True

    # Verify star_student's Futsal matches and Basketball matches do NOT overlap
    star_fut = [
        m for m in Match.objects.filter(fixture_batch=batch1)
        if m.participants.filter(registration=fut_regs[0]).exists() and m.start_time
    ]
    star_bb = [
        m for m in Match.objects.filter(fixture_batch=batch2)
        if m.participants.filter(registration=bb_regs[0]).exists() and m.start_time
    ]
    for mf in star_fut:
        for mb in star_bb:
            if mf.scheduled_date == mb.scheduled_date:
                assert not (mf.start_time < mb.end_time and mb.start_time < mf.end_time), (
                    f"Cross-sport clash detected: {mf.match_code} ({mf.start_time}-{mf.end_time}) "
                    f"overlaps {mb.match_code} ({mb.start_time}-{mb.end_time})"
                )


def test_result_approval_rejection_correction_and_rankings(seeded_db):
    tournament, admin, editor = seeded_db
    cat, regs = _make_teams(tournament, "Futsal", count=4)
    venue = Venue.objects.get(code="FUT-A")
    batch = generate_and_schedule_fixtures(
        sport_category=cat,
        registrations=regs,
        dates=[tournament.start_date, tournament.end_date],
        venues=[venue],
        fmt=TournamentFormat.SINGLE_ROUND_ROBIN,
        generated_by=admin,
    )
    match = batch.matches.first()
    p1 = match.participants.get(slot=1).registration
    p2 = match.participants.get(slot=2).registration

    # Live score creates real-time event
    update_live_score(match=match, score_data={"goals_a": 2, "goals_b": 1}, user=editor)
    assert TournamentEvent.objects.filter(event_type="LIVE_SCORE_UPDATED", entity_id=str(match.id)).exists()

    # Pending submission does NOT alter official standings
    sub1 = ResultSubmission.objects.create(
        match=match, submitted_by=editor, status=SubmissionStatus.PENDING,
        scoring_type="FUTSAL", score_data={"goals_a": 3, "goals_b": 1}, winner=p1,
    )
    assert Standing.objects.filter(sport_category=cat).count() == 0

    # Editor cannot approve their own result
    with pytest.raises(PermissionDenied):
        review_result_submission(submission=sub1, reviewer=editor, decision="APPROVED")

    # Admin rejects -> standings remain unchanged
    review_result_submission(submission=sub1, reviewer=admin, decision="REJECTED", remarks="Typo in score")
    assert Standing.objects.filter(sport_category=cat).count() == 0

    # Resubmit & Admin approves -> standings update!
    sub2 = ResultSubmission.objects.create(
        match=match, submitted_by=editor, status=SubmissionStatus.PENDING,
        scoring_type="FUTSAL", score_data={"goals_a": 2, "goals_b": 0}, winner=p1,
    )
    review_result_submission(submission=sub2, reviewer=admin, decision="APPROVED", remarks="Verified")
    assert Standing.objects.get(sport_category=cat, registration=p1).won == 1
    assert Standing.objects.get(sport_category=cat, registration=p2).lost == 1

    # Correction workflow preserves superseded result and updates standings
    sub3 = ResultSubmission.objects.create(
        match=match, submitted_by=editor, status=SubmissionStatus.PENDING,
        scoring_type="FUTSAL", score_data={"goals_a": 1, "goals_b": 2}, winner=p2,
        is_correction=True, correction_reason="Referee sheet revised", supersedes=sub2,
    )
    review_result_submission(submission=sub3, reviewer=admin, decision="APPROVED", remarks="Approved correction")
    sub2.refresh_from_db()
    assert sub2.status == SubmissionStatus.SUPERSEDED
    assert Standing.objects.get(sport_category=cat, registration=p2).won == 1
    assert Standing.objects.get(sport_category=cat, registration=p1).lost == 1

    # Award -> configurable department ranking
    Award.objects.create(tournament=tournament, sport_category=cat, award_type="GOLD", title="Futsal Champion", team=p2.team, department=p2.team.department)
    ranks = recalculate_department_rankings(tournament)
    assert len(ranks) == 1
    assert ranks[0].gold == 1
    assert ranks[0].total_points == 10.0


def test_all_8_pdf_documents_and_excel_and_backup(seeded_db):
    tournament, admin, _ = seeded_db
    cat, regs = _make_teams(tournament, "Volleyball", count=4)
    batch = generate_and_schedule_fixtures(
        sport_category=cat,
        registrations=regs,
        dates=[tournament.start_date],
        venues=[Venue.objects.get(code="VB-1")],
        fmt=TournamentFormat.KNOCKOUT,
        generated_by=admin,
    )
    sample_match = batch.matches.first()

    for doc_type in ["schedule", "sport_fixtures", "bracket", "round_robin", "scoresheet", "team_list", "rankings", "awards"]:
        pdf_bytes, fname = build_pdf_response(
            doc_type=doc_type, tournament=tournament, sport_category=cat, match=sample_match
        )
        assert pdf_bytes.startswith(b"%PDF"), f"{doc_type} did not generate valid PDF bytes"
        assert fname.endswith(".pdf")

    tpl = build_excel_template("PARTICIPANTS")
    assert len(tpl) > 500

    rec = create_logical_backup(user=admin, notes="Automated test backup")
    assert rec.is_validated is True
    assert len(rec.checksum_sha256) == 64
    assert rec.size_bytes > 100
