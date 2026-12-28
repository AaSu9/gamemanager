from datetime import date, timedelta

from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminOrReadOnly, IsAdminRole
from apps.core.services import emit_realtime_event, record_audit
from apps.fixtures.engine import generate_and_schedule_fixtures, verify_draw_reproducibility
from apps.fixtures.models import DrawHistory, FixtureBatch, Group
from apps.sports.models import SportCategory
from apps.teams.models import Registration
from apps.venues.models import Venue


class DrawHistorySerializer(serializers.ModelSerializer):
    sport_category_name = serializers.CharField(source="sport_category.name", read_only=True)

    class Meta:
        model = DrawHistory
        fields = [
            "id",
            "sport_category",
            "sport_category_name",
            "seed_value",
            "is_seeded",
            "configuration",
            "input_registrations",
            "pairings",
            "byes",
            "verification_hash",
            "is_approved",
            "approved_at",
            "created_at",
        ]


class FixtureBatchSerializer(serializers.ModelSerializer):
    sport_category_name = serializers.CharField(source="sport_category.name", read_only=True)
    draw_seed = serializers.CharField(source="draw.seed_value", read_only=True, default=None)

    class Meta:
        model = FixtureBatch
        fields = [
            "id",
            "sport_category",
            "sport_category_name",
            "format_used",
            "algorithm",
            "draw",
            "draw_seed",
            "parameters",
            "quality_report",
            "conflicts",
            "is_feasible",
            "status",
            "approved_at",
            "created_at",
        ]


class GroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ["id", "sport_category", "name", "code", "display_order", "registrations"]


class DrawHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DrawHistory.objects.select_related("sport_category").all()
    serializer_class = DrawHistorySerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["sport_category", "is_approved"]

    @action(detail=True, methods=["get"])
    def verify(self, request, pk=None):
        draw = self.get_object()
        return Response(verify_draw_reproducibility(draw))


class GroupViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Group.objects.select_related("sport_category").all()
    serializer_class = GroupSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["sport_category"]


class FixtureBatchViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = FixtureBatch.objects.select_related("sport_category", "draw").all()
    serializer_class = FixtureBatchSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["sport_category", "status", "is_feasible"]

    @action(detail=False, methods=["post"], permission_classes=[IsAdminRole])
    def generate(self, request):
        data = request.data
        cat_id = data.get("sport_category")
        if not cat_id:
            return Response({"detail": "sport_category is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            cat = SportCategory.objects.select_related("tournament", "sport").get(id=cat_id)
        except SportCategory.DoesNotExist:
            return Response({"detail": "Sport category not found."}, status=status.HTTP_404_NOT_FOUND)

        reg_ids = data.get("registration_ids")
        qs = Registration.objects.filter(sport_category=cat, status="APPROVED", is_eligible=True)
        if reg_ids:
            qs = qs.filter(id__in=reg_ids)
        regs = list(qs.select_related("team", "participant"))

        date_strs = data.get("dates") or []
        if date_strs:
            dates = [date.fromisoformat(d) for d in date_strs]
        else:
            cur = cat.tournament.start_date
            dates = []
            while cur <= cat.tournament.end_date:
                dates.append(cur)
                cur += timedelta(days=1)

        venue_ids = data.get("venue_ids") or []
        if venue_ids:
            venues = list(Venue.objects.filter(id__in=venue_ids))
        else:
            compat = list(Venue.objects.filter(compatible_sports=cat.sport, is_active=True, under_maintenance=False))
            venues = compat or list(Venue.objects.filter(is_active=True, under_maintenance=False))

        try:
            batch = generate_and_schedule_fixtures(
                sport_category=cat,
                registrations=regs,
                dates=dates,
                venues=venues,
                fmt=data.get("format") or cat.tournament_format,
                seed_value=data.get("seed_value") or None,
                is_seeded=bool(data.get("is_seeded", False)),
                duration_min=data.get("duration_min"),
                buffer_min=data.get("buffer_min"),
                min_rest_min=data.get("min_rest_min"),
                num_groups=data.get("num_groups"),
                advancing_per_group=data.get("advancing_per_group"),
                best_of_count=data.get("best_of_count"),
                generated_by=request.user,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        record_audit(
            actor=request.user,
            action="FIXTURES_GENERATED",
            entity_type="FixtureBatch",
            entity_id=batch.id,
            summary=f"Generated {batch.quality_report.get('total_matches', 0)} fixtures for {cat.name}.",
            request=request,
        )
        return Response(self.get_serializer(batch).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def publish(self, request, pk=None):
        batch = self.get_object()
        now = timezone.now()
        batch.status = "PUBLISHED"
        batch.approved_by = request.user
        batch.approved_at = now
        batch.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
        if batch.draw_id:
            batch.draw.is_approved = True
            batch.draw.approved_by = request.user
            batch.draw.approved_at = now
            batch.draw.save(update_fields=["is_approved", "approved_by", "approved_at"])
        batch.matches.update(is_published=True)

        emit_realtime_event(
            event_type="FIXTURES_PUBLISHED",
            tournament_id=batch.sport_category.tournament_id,
            entity_type="FixtureBatch",
            entity_id=batch.id,
            payload={"sport_category": batch.sport_category.name, "batch_id": str(batch.id)},
        )
        record_audit(
            actor=request.user,
            action="FIXTURES_PUBLISHED",
            entity_type="FixtureBatch",
            entity_id=batch.id,
            summary=f"Approved & published fixture batch for {batch.sport_category.name}.",
            request=request,
        )
        return Response(self.get_serializer(batch).data)
