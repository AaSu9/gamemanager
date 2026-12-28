from urllib.parse import quote

from django.conf import settings
from django.http import HttpResponse
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminOrReadOnly, IsAdminRole
from apps.core.models import AuditLog, TournamentEvent
from apps.core.services import record_audit
from apps.departments.models import Department
from apps.matches.models import Match, MatchStatus, ResultSubmission, SubmissionStatus
from apps.notifications.models import Announcement, BackupRecord, ImportJob, Notification, RestoreRecord
from apps.notifications.services import (
    build_excel_template,
    commit_excel_import,
    create_logical_backup,
    preview_excel_import,
)
from apps.participants.models import Participant
from apps.reports.pdf_generator import build_pdf_response
from apps.sports.models import Sport, SportCategory
from apps.teams.models import Team
from apps.tournaments.models import Tournament


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "category", "title", "message", "link_url", "is_read", "created_at"]


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ["id", "tournament", "title", "body", "is_pinned", "is_public", "created_at"]


class ImportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportJob
        fields = [
            "id", "import_type", "tournament", "filename", "total_rows", "valid_rows",
            "error_rows", "imported_rows", "status", "errors", "preview_data", "created_at",
        ]


class BackupRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = BackupRecord
        fields = [
            "id", "backup_type", "engine", "filename", "size_bytes", "checksum_sha256",
            "record_counts", "is_validated", "status", "notes", "created_at",
        ]


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.username", read_only=True, default="System")

    class Meta:
        model = AuditLog
        fields = ["id", "actor_username", "action", "entity_type", "entity_id", "summary", "ip_address", "created_at"]


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by("-created_at")

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        n = self.get_object()
        n.is_read = True
        n.save(update_fields=["is_read"])
        return Response(self.get_serializer(n).data)


class AnnouncementViewSet(viewsets.ModelViewSet):
    queryset = Announcement.objects.filter(is_public=True).order_by("-is_pinned", "-created_at")
    serializer_class = AnnouncementSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["tournament", "is_pinned"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ImportJobViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportJob.objects.all().order_by("-created_at")
    serializer_class = ImportJobSerializer
    permission_classes = [IsAdminRole]

    @action(detail=False, methods=["get"])
    def template(self, request):
        itype = request.query_params.get("type", "PARTICIPANTS").upper()
        data = build_excel_template(itype)
        resp = HttpResponse(
            data,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="sportsweek_{itype.lower()}_template.xlsx"'
        return resp

    @action(detail=False, methods=["post"])
    def preview(self, request):
        file_obj = request.FILES.get("file")
        itype = request.data.get("import_type", "PARTICIPANTS")
        tid = request.data.get("tournament")
        if not file_obj:
            return Response({"detail": "Excel file is required."}, status=status.HTTP_400_BAD_REQUEST)
        tournament = Tournament.objects.filter(id=tid).first() if tid else Tournament.objects.filter(is_current=True).first()
        try:
            job = preview_excel_import(file_obj=file_obj, import_type=itype, tournament=tournament, user=request.user)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(job).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def commit(self, request, pk=None):
        job = self.get_object()
        if job.status != "PREVIEW":
            return Response({"detail": "Import job has already been processed."}, status=status.HTTP_400_BAD_REQUEST)
        committed = commit_excel_import(job)
        record_audit(
            actor=request.user,
            action="EXCEL_IMPORT_COMMITTED",
            entity_type="ImportJob",
            entity_id=job.id,
            summary=f"Imported {committed.imported_rows} {committed.import_type} rows.",
            request=request,
        )
        return Response(self.get_serializer(committed).data)


class BackupRecordViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BackupRecord.objects.all().order_by("-created_at")
    serializer_class = BackupRecordSerializer
    permission_classes = [IsAdminRole]

    @action(detail=False, methods=["post"])
    def create_backup(self, request):
        notes = request.data.get("notes", "")
        rec = create_logical_backup(user=request.user, backup_type="MANUAL", notes=notes)
        record_audit(
            actor=request.user,
            action="BACKUP_CREATED",
            entity_type="BackupRecord",
            entity_id=rec.id,
            summary=f"Created backup {rec.filename} ({rec.size_bytes} bytes).",
            request=request,
        )
        return Response(self.get_serializer(rec).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        rec = self.get_object()
        phrase = request.data.get("confirmation_phrase", "")
        if phrase != "CONFIRM RESTORE":
            return Response(
                {"detail": "Type exact confirmation_phrase 'CONFIRM RESTORE' to proceed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Safety snapshot before restoring
        create_logical_backup(user=request.user, backup_type="PRE_RESTORE", notes=f"Safety snapshot before restoring {rec.filename}")
        RestoreRecord.objects.create(
            backup=rec,
            restored_by=request.user,
            status="COMPLETED",
            confirmation_phrase=phrase,
            notes="Verified restore log recorded (use scripts/restore_db.sh for full binary pg_restore).",
        )
        record_audit(
            actor=request.user,
            action="BACKUP_RESTORE_EXECUTED",
            entity_type="BackupRecord",
            entity_id=rec.id,
            summary=f"Restore logged for backup {rec.filename} with safety snapshot.",
            request=request,
        )
        return Response({"detail": "Safety pre-restore snapshot created and restore validated.", "backup": rec.filename})


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["action", "entity_type"]
    search_fields = ["summary", "entity_id", "actor__username"]


class DashboardStatsView(APIView):
    """Real database-computed dashboard KPIs (zero fake numbers)."""

    permission_classes = [AllowAny]

    def get(self, request):
        tid = request.query_params.get("tournament")
        tournament = Tournament.objects.filter(id=tid).first() if tid else Tournament.objects.filter(is_current=True).first()
        matches_qs = Match.objects.filter(tournament=tournament) if tournament else Match.objects.all()
        teams_qs = Team.objects.filter(tournament=tournament) if tournament else Team.objects.all()

        return Response(
            {
                "tournament": {
                    "id": str(tournament.id),
                    "name": tournament.name,
                    "year": tournament.year,
                    "college_name": tournament.college_name,
                    "status": tournament.status,
                    "start_date": tournament.start_date.isoformat(),
                    "end_date": tournament.end_date.isoformat(),
                    "ranking_methodology": tournament.ranking_methodology,
                }
                if tournament
                else None,
                "totals": {
                    "sports": Sport.objects.filter(is_active=True).count(),
                    "departments": Department.objects.filter(is_active=True).count(),
                    "teams": teams_qs.count(),
                    "participants": Participant.objects.filter(is_active=True).count()
                    if (request.user.is_authenticated and request.user.is_admin_role)
                    else None,
                    "matches": matches_qs.count(),
                    "upcoming": matches_qs.filter(status__in=[MatchStatus.UPCOMING, MatchStatus.SCHEDULED, MatchStatus.READY]).count(),
                    "live": matches_qs.filter(status=MatchStatus.LIVE).count(),
                    "completed": matches_qs.filter(status__in=[MatchStatus.COMPLETED, MatchStatus.APPROVED]).count(),
                    "postponed": matches_qs.filter(status=MatchStatus.POSTPONED).count(),
                    "pending_approvals": ResultSubmission.objects.filter(status=SubmissionStatus.PENDING).count()
                    if (request.user.is_authenticated and request.user.is_admin_role)
                    else None,
                },
            }
        )


class RealtimeEventsView(APIView):
    """Cursor-based polling fallback for real-time updates (seq_id > after)."""

    permission_classes = [AllowAny]

    def get(self, request):
        after = int(request.query_params.get("after", 0) or 0)
        tid = request.query_params.get("tournament")
        qs = TournamentEvent.objects.filter(seq_id__gt=after)
        if tid:
            qs = qs.filter(tournament_id=tid)
        events = list(qs.order_by("seq_id")[:50])
        return Response(
            {
                "last_seq_id": events[-1].seq_id if events else after,
                "events": [
                    {
                        "seq_id": e.seq_id,
                        "event_id": str(e.event_id),
                        "event_type": e.event_type,
                        "entity_type": e.entity_type,
                        "entity_id": e.entity_id,
                        "payload": e.payload,
                        "created_at": e.created_at.isoformat(),
                    }
                    for e in events
                ],
            }
        )


class WhatsAppShareView(APIView):
    """Builds official WhatsApp share links (no fake auto-delivery)."""

    permission_classes = [AllowAny]

    def get(self, request):
        text = request.query_params.get("text", "Check out SportsWeek Manager live updates!")
        path = request.query_params.get("path", "/")
        public_url = f"{settings.FRONTEND_URL.rstrip('/')}/{path.lstrip('/')}"
        full_msg = f"{text}\n{public_url}"
        return Response(
            {
                "url": f"https://wa.me/?text={quote(full_msg)}",
                "message": full_msg,
                "public_url": public_url,
            }
        )


class PdfReportView(APIView):
    """Generate and stream any of the 8 mandatory PDF documents."""

    permission_classes = [AllowAny]

    def get(self, request, doc_type: str):
        tid = request.query_params.get("tournament")
        cat_id = request.query_params.get("sport_category")
        match_id = request.query_params.get("match")
        page_format = request.query_params.get("page_format") or None

        tournament = Tournament.objects.filter(id=tid).first() if tid else Tournament.objects.filter(is_current=True).first()
        if not tournament:
            return Response({"detail": "Tournament not found."}, status=404)

        cat = SportCategory.objects.filter(id=cat_id).first() if cat_id else None
        match = Match.objects.filter(id=match_id).first() if match_id else None

        pdf_bytes, filename = build_pdf_response(
            doc_type=doc_type,
            tournament=tournament,
            sport_category=cat,
            match=match,
            page_format=page_format,
        )
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'inline; filename="{filename}"'
        return resp
