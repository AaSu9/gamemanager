from datetime import date, time, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminOrReadOnly, IsAdminRole, IsEditorOrAdmin
from apps.core.services import emit_realtime_event, record_audit
from apps.fixtures.engine import suggest_reschedule_slots
from apps.matches.models import (
    Match,
    MatchParticipant,
    MatchStatus,
    MatchStatusHistory,
    PlayerStat,
    RescheduleHistory,
    ResultSubmission,
    SubmissionStatus,
)
from apps.matches.services import review_result_submission, update_live_score
from apps.venues.models import Venue


class MatchParticipantSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    department_code = serializers.SerializerMethodField()

    class Meta:
        model = MatchParticipant
        fields = [
            "id",
            "slot",
            "registration",
            "display_name",
            "department_code",
            "placeholder_label",
            "score_display",
            "numeric_score",
            "is_winner",
        ]

    def get_department_code(self, obj):
        if obj.registration_id:
            if obj.registration.team_id:
                return obj.registration.team.department.code
            if obj.registration.participant_id:
                return obj.registration.participant.department.code
        return ""


class MatchSerializer(serializers.ModelSerializer):
    participants = MatchParticipantSerializer(many=True, read_only=True)
    sport_name = serializers.CharField(source="sport_category.sport.name", read_only=True)
    sport_accent = serializers.CharField(source="sport_category.sport.accent_color", read_only=True)
    scoring_type = serializers.CharField(source="sport_category.sport.scoring_type", read_only=True)
    sport_category_name = serializers.CharField(source="sport_category.name", read_only=True)
    venue_name = serializers.CharField(source="venue.name", read_only=True, default="TBD")
    group_name = serializers.CharField(source="group.name", read_only=True, default="")
    winner_name = serializers.CharField(source="official_winner.display_name", read_only=True, default="")
    assigned_editor_username = serializers.CharField(
        source="assigned_editor.username", read_only=True, default=""
    )

    class Meta:
        model = Match
        fields = [
            "id",
            "match_code",
            "tournament",
            "sport_category",
            "sport_category_name",
            "sport_name",
            "sport_accent",
            "scoring_type",
            "group",
            "group_name",
            "stage",
            "round_number",
            "round_label",
            "match_number",
            "series_game",
            "next_match",
            "next_slot",
            "venue",
            "venue_name",
            "scheduled_date",
            "start_time",
            "end_time",
            "expected_duration_min",
            "status",
            "assigned_editor",
            "assigned_editor_username",
            "is_published",
            "is_bye",
            "live_score_data",
            "official_score_data",
            "official_winner",
            "winner_name",
            "is_draw",
            "notes",
            "sync_version",
            "participants",
        ]


class ResultSubmissionSerializer(serializers.ModelSerializer):
    match_code = serializers.CharField(source="match.match_code", read_only=True)
    sport_name = serializers.CharField(source="match.sport_category.sport.name", read_only=True)
    submitted_by_username = serializers.CharField(source="submitted_by.username", read_only=True, default="")
    winner_name = serializers.CharField(source="winner.display_name", read_only=True, default="")

    class Meta:
        model = ResultSubmission
        fields = [
            "id",
            "match",
            "match_code",
            "sport_name",
            "submitted_by",
            "submitted_by_username",
            "status",
            "scoring_type",
            "score_data",
            "player_stats_data",
            "winner",
            "winner_name",
            "is_draw",
            "notes",
            "submitted_at",
            "is_correction",
            "correction_reason",
            "supersedes",
            "created_at",
        ]
        read_only_fields = ["submitted_by", "status", "submitted_at"]


class PlayerStatLeaderboardSerializer(serializers.ModelSerializer):
    participant_name = serializers.CharField(source="participant.full_name", read_only=True)
    department_code = serializers.CharField(source="participant.department.code", read_only=True)
    sport_name = serializers.CharField(source="sport.name", read_only=True)

    class Meta:
        model = PlayerStat
        fields = ["id", "sport", "sport_name", "participant_name", "department_code", "stat_key", "value"]


class MatchViewSet(viewsets.ModelViewSet):
    queryset = (
        Match.objects.select_related(
            "sport_category__sport", "venue", "group", "official_winner__team", "official_winner__participant", "assigned_editor"
        )
        .prefetch_related("participants__registration__team__department", "participants__registration__participant__department")
        .all()
    )
    serializer_class = MatchSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = [
        "tournament",
        "sport_category",
        "sport_category__sport",
        "venue",
        "scheduled_date",
        "status",
        "stage",
        "is_published",
        "assigned_editor",
    ]
    search_fields = ["match_code", "round_label", "participants__registration__team__name"]

    @action(detail=True, methods=["post"], permission_classes=[IsEditorOrAdmin])
    def live_score(self, request, pk=None):
        match = self.get_object()
        score_data = request.data.get("score_data")
        if not isinstance(score_data, dict):
            return Response({"detail": "score_data object is required."}, status=status.HTTP_400_BAD_REQUEST)
        updated = update_live_score(match=match, score_data=score_data, user=request.user, request=request)
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def postpone(self, request, pk=None):
        match = self.get_object()
        reason = request.data.get("reason", "").strip()
        if not reason:
            return Response({"detail": "A reason is required to postpone a match."}, status=status.HTTP_400_BAD_REQUEST)
        old_status = match.status
        match.status = MatchStatus.POSTPONED
        match.notes = f"{match.notes}\n[Postponed] {reason}".strip()
        match.save(update_fields=["status", "notes", "updated_at"])
        MatchStatusHistory.objects.create(
            match=match, old_status=old_status, new_status=MatchStatus.POSTPONED, changed_by=request.user, reason=reason
        )
        # Build alternative slot suggestions
        cur = match.tournament.start_date
        dates = []
        while cur <= match.tournament.end_date:
            dates.append(cur)
            cur += timedelta(days=1)
        suggestions = suggest_reschedule_slots(match=match, candidate_dates=dates)
        emit_realtime_event(
            event_type="MATCH_POSTPONED",
            tournament_id=match.tournament_id,
            entity_type="Match",
            entity_id=match.id,
            payload={"match_code": match.match_code, "reason": reason},
        )
        record_audit(
            actor=request.user,
            action="MATCH_POSTPONED",
            entity_type="Match",
            entity_id=match.id,
            summary=f"Postponed {match.match_code}: {reason}",
            request=request,
        )
        return Response({"match": self.get_serializer(match).data, "suggested_slots": suggestions})

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def reschedule(self, request, pk=None):
        match = self.get_object()
        new_date_str = request.data.get("date")
        new_start_str = request.data.get("start_time")
        new_venue_id = request.data.get("venue_id")
        reason = request.data.get("reason", "Rescheduled by Admin")
        if not new_date_str or not new_start_str:
            return Response({"detail": "date and start_time are required."}, status=status.HTTP_400_BAD_REQUEST)

        new_date = date.fromisoformat(new_date_str)
        hh, mm = map(int, new_start_str.split(":")[:2])
        new_start = time(hh, mm)
        total_min = hh * 60 + mm + (match.expected_duration_min or 40)
        new_end = time((total_min // 60) % 24, total_min % 60)
        new_venue = Venue.objects.filter(id=new_venue_id).first() if new_venue_id else match.venue

        RescheduleHistory.objects.create(
            match=match,
            old_venue=match.venue,
            old_date=match.scheduled_date,
            old_start_time=match.start_time,
            new_venue=new_venue,
            new_date=new_date,
            new_start_time=new_start,
            reason=reason,
            status="APPROVED",
            requested_by=request.user,
            approved_by=request.user,
        )
        match.venue = new_venue
        match.scheduled_date = new_date
        match.start_time = new_start
        match.end_time = new_end
        match.status = MatchStatus.SCHEDULED
        match.save(update_fields=["venue", "scheduled_date", "start_time", "end_time", "status", "updated_at"])

        emit_realtime_event(
            event_type="MATCH_RESCHEDULED",
            tournament_id=match.tournament_id,
            entity_type="Match",
            entity_id=match.id,
            payload={"match_code": match.match_code, "date": new_date_str, "start_time": new_start_str},
        )
        record_audit(
            actor=request.user,
            action="MATCH_RESCHEDULED",
            entity_type="Match",
            entity_id=match.id,
            summary=f"Rescheduled {match.match_code} to {new_date_str} {new_start_str}.",
            request=request,
        )
        return Response(self.get_serializer(match).data)

    @action(detail=True, methods=["get"], permission_classes=[IsAdminRole])
    def suggest_slots(self, request, pk=None):
        match = self.get_object()
        cur = match.tournament.start_date
        dates = []
        while cur <= match.tournament.end_date:
            dates.append(cur)
            cur += timedelta(days=1)
        return Response({"suggested_slots": suggest_reschedule_slots(match=match, candidate_dates=dates)})


class ResultSubmissionViewSet(viewsets.ModelViewSet):
    queryset = ResultSubmission.objects.select_related(
        "match__sport_category__sport", "submitted_by", "winner__team", "winner__participant"
    ).all()
    serializer_class = ResultSubmissionSerializer
    permission_classes = [IsEditorOrAdmin]
    filterset_fields = ["match", "status", "is_correction", "submitted_by"]

    def perform_create(self, serializer):
        match = serializer.validated_data["match"]
        is_corr = bool(serializer.validated_data.get("is_correction", False))
        reason = (serializer.validated_data.get("correction_reason") or "").strip()
        if is_corr and not reason:
            raise ValidationError("A correction_reason is required when correcting an approved result.")
        supersedes = None
        if is_corr:
            supersedes = ResultSubmission.objects.filter(match=match, status=SubmissionStatus.APPROVED).first()

        sub = serializer.save(
            submitted_by=self.request.user,
            scoring_type=match.sport_category.sport.scoring_type,
            status=SubmissionStatus.DRAFT,
            supersedes=supersedes,
        )
        record_audit(
            actor=self.request.user,
            action="RESULT_DRAFT_CREATED",
            entity_type="ResultSubmission",
            entity_id=sub.id,
            summary=f"Saved draft result for {match.match_code}.",
            request=self.request,
        )

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        sub = self.get_object()
        if sub.status not in (SubmissionStatus.DRAFT, SubmissionStatus.REJECTED):
            return Response(
                {"detail": f"Cannot submit a result with status {sub.status}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        sub.status = SubmissionStatus.PENDING
        sub.submitted_at = timezone.now()
        sub.save(update_fields=["status", "submitted_at", "updated_at"])
        sub.match.status = MatchStatus.AWAITING_APPROVAL
        sub.match.save(update_fields=["status", "updated_at"])
        record_audit(
            actor=request.user,
            action="RESULT_SUBMITTED",
            entity_type="ResultSubmission",
            entity_id=sub.id,
            summary=f"Submitted result for {sub.match.match_code} awaiting Admin approval.",
            request=request,
        )
        emit_realtime_event(
            event_type="RESULT_SUBMITTED",
            tournament_id=sub.match.tournament_id,
            entity_type="Match",
            entity_id=sub.match_id,
            payload={"match_code": sub.match.match_code},
        )
        return Response(self.get_serializer(sub).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def review(self, request, pk=None):
        sub = self.get_object()
        decision = request.data.get("decision", "").upper()
        remarks = request.data.get("remarks", "")
        try:
            reviewed = review_result_submission(
                submission=sub, reviewer=request.user, decision=decision, remarks=remarks, request=request
            )
        except (ValidationError, PermissionDenied) as exc:
            code = status.HTTP_403_FORBIDDEN if isinstance(exc, PermissionDenied) else status.HTTP_400_BAD_REQUEST
            return Response({"detail": str(exc)}, status=code)
        return Response(self.get_serializer(reviewed).data)
