from django.db.models import Sum
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminOrReadOnly, IsAdminRole
from apps.matches.models import PlayerStat
from apps.rankings.models import Award, DepartmentRanking, RankingRule, Standing
from apps.rankings.services import recalculate_department_rankings
from apps.tournaments.models import Tournament


class RankingRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = RankingRule
        fields = [
            "id",
            "tournament",
            "gold_points",
            "silver_points",
            "bronze_points",
            "fourth_points",
            "participation_points",
            "match_win_bonus",
            "extra_positions",
            "tie_break_order",
        ]


class StandingSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source="registration.display_name", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True, default="")
    sport_category_name = serializers.CharField(source="sport_category.name", read_only=True)

    class Meta:
        model = Standing
        fields = [
            "id",
            "sport_category",
            "sport_category_name",
            "group",
            "group_name",
            "registration",
            "team_name",
            "played",
            "won",
            "drawn",
            "lost",
            "scored",
            "conceded",
            "difference",
            "points",
            "rank",
        ]


class DepartmentRankingSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_color = serializers.CharField(source="department.color", read_only=True)

    class Meta:
        model = DepartmentRanking
        fields = [
            "id",
            "tournament",
            "department",
            "department_name",
            "department_code",
            "department_color",
            "gold",
            "silver",
            "bronze",
            "fourth",
            "total_medals",
            "total_points",
            "rank",
        ]


class AwardSerializer(serializers.ModelSerializer):
    sport_category_name = serializers.CharField(source="sport_category.name", read_only=True, default="Overall")
    department_code = serializers.CharField(source="department.code", read_only=True, default="")
    participant_name = serializers.CharField(source="participant.full_name", read_only=True, default="")
    team_name = serializers.CharField(source="team.name", read_only=True, default="")

    class Meta:
        model = Award
        fields = [
            "id",
            "tournament",
            "sport_category",
            "sport_category_name",
            "award_type",
            "title",
            "team",
            "team_name",
            "participant",
            "participant_name",
            "department",
            "department_code",
            "notes",
        ]


class RankingRuleViewSet(viewsets.ModelViewSet):
    queryset = RankingRule.objects.all()
    serializer_class = RankingRuleSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["tournament"]

    def perform_update(self, serializer):
        rule = serializer.save()
        recalculate_department_rankings(rule.tournament)


class StandingViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Standing.objects.select_related(
        "sport_category", "group", "registration__team", "registration__participant"
    ).all()
    serializer_class = StandingSerializer
    filterset_fields = ["sport_category", "group"]


class DepartmentRankingViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DepartmentRanking.objects.select_related("department").all()
    serializer_class = DepartmentRankingSerializer
    filterset_fields = ["tournament"]

    @action(detail=False, methods=["post"], permission_classes=[IsAdminRole])
    def recalculate(self, request):
        tid = request.data.get("tournament")
        t = Tournament.objects.filter(id=tid).first() if tid else Tournament.objects.filter(is_current=True).first()
        if not t:
            return Response({"detail": "Tournament not found."}, status=404)
        rows = recalculate_department_rankings(t)
        return Response(self.get_serializer(rows, many=True).data)


class AwardViewSet(viewsets.ModelViewSet):
    queryset = Award.objects.select_related("sport_category", "department", "team", "participant").all()
    serializer_class = AwardSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["tournament", "sport_category", "award_type", "department"]

    def perform_create(self, serializer):
        award = serializer.save()
        recalculate_department_rankings(award.tournament)

    def perform_update(self, serializer):
        award = serializer.save()
        recalculate_department_rankings(award.tournament)

    def perform_destroy(self, instance):
        t = instance.tournament
        instance.delete()
        recalculate_department_rankings(t)


class LeaderboardView(APIView):
    """Public aggregated sport-specific player leaderboard (approved stats only)."""

    def get(self, request):
        sport_id = request.query_params.get("sport")
        stat_key = request.query_params.get("stat_key")
        tournament_id = request.query_params.get("tournament")

        qs = PlayerStat.objects.select_related("participant__department", "sport")
        if tournament_id:
            qs = qs.filter(tournament_id=tournament_id)
        if sport_id:
            qs = qs.filter(sport_id=sport_id)
        if stat_key:
            qs = qs.filter(stat_key=stat_key)

        rows = (
            qs.values(
                "participant_id",
                "participant__full_name",
                "participant__department__code",
                "sport__name",
                "stat_key",
            )
            .annotate(total=Sum("value"))
            .order_by("-total")[:25]
        )
        return Response(list(rows))
