from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminOrReadOnly, IsAdminRole
from apps.core.services import record_audit
from apps.rankings.models import RankingRule
from apps.tournaments.models import Tournament, TournamentStatus


class TournamentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tournament
        fields = [
            "id",
            "name",
            "slug",
            "year",
            "college_name",
            "college_short_name",
            "logo_url",
            "tagline",
            "description",
            "start_date",
            "end_date",
            "venue_summary",
            "status",
            "is_current",
            "is_archived",
            "ranking_methodology",
            "settings",
            "created_at",
            "updated_at",
        ]


class TournamentViewSet(viewsets.ModelViewSet):
    queryset = Tournament.objects.all().order_by("-year", "-start_date")
    serializer_class = TournamentSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["year", "status", "is_current", "is_archived"]
    search_fields = ["name", "college_name", "tagline"]

    def perform_create(self, serializer):
        t = serializer.save()
        RankingRule.objects.get_or_create(tournament=t)
        record_audit(
            actor=self.request.user,
            action="TOURNAMENT_CREATED",
            entity_type="Tournament",
            entity_id=t.id,
            summary=f"Created tournament {t.name} ({t.year}).",
            request=self.request,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def archive(self, request, pk=None):
        t = self.get_object()
        t.status = TournamentStatus.ARCHIVED
        t.is_archived = True
        t.is_current = False
        t.save(update_fields=["status", "is_archived", "is_current", "updated_at"])
        record_audit(
            actor=request.user,
            action="TOURNAMENT_ARCHIVED",
            entity_type="Tournament",
            entity_id=t.id,
            summary=f"Archived tournament {t.name} ({t.year}).",
            request=request,
        )
        return Response(self.get_serializer(t).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def set_current(self, request, pk=None):
        t = self.get_object()
        Tournament.objects.exclude(id=t.id).update(is_current=False)
        t.is_current = True
        t.save(update_fields=["is_current", "updated_at"])
        record_audit(
            actor=request.user,
            action="TOURNAMENT_SET_CURRENT",
            entity_type="Tournament",
            entity_id=t.id,
            summary=f"Set {t.name} ({t.year}) as current tournament.",
            request=request,
        )
        return Response(self.get_serializer(t).data, status=status.HTTP_200_OK)
