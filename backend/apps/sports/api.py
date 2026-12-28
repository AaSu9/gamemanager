from django.utils.text import slugify
from rest_framework import serializers, viewsets

from apps.accounts.permissions import IsAdminOrReadOnly
from apps.core.services import record_audit
from apps.sports.models import Sport, SportCategory, StatDefinition


class StatDefinitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = StatDefinition
        fields = [
            "id",
            "sport",
            "key",
            "label",
            "scope",
            "data_type",
            "is_leaderboard",
            "sort_order",
            "display_order",
        ]


class SportSerializer(serializers.ModelSerializer):
    stat_definitions = StatDefinitionSerializer(many=True, read_only=True)

    class Meta:
        model = Sport
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "icon",
            "accent_color",
            "competition_type",
            "players_on_field",
            "min_team_size",
            "max_team_size",
            "max_substitutes",
            "default_match_duration_min",
            "default_buffer_min",
            "default_rest_min",
            "default_format",
            "scoring_type",
            "scoring_schema",
            "tie_break_rules",
            "award_templates",
            "is_active",
            "stat_definitions",
        ]
        extra_kwargs = {"slug": {"required": False}}

    def validate(self, attrs):
        if not attrs.get("slug") and attrs.get("name"):
            attrs["slug"] = slugify(attrs["name"])
        return attrs


class SportCategorySerializer(serializers.ModelSerializer):
    sport_name = serializers.CharField(source="sport.name", read_only=True)
    sport_accent = serializers.CharField(source="sport.accent_color", read_only=True)
    scoring_type = serializers.CharField(source="sport.scoring_type", read_only=True)
    registration_count = serializers.SerializerMethodField()

    class Meta:
        model = SportCategory
        fields = [
            "id",
            "tournament",
            "sport",
            "sport_name",
            "sport_accent",
            "scoring_type",
            "name",
            "category",
            "competition_type",
            "tournament_format",
            "department_based",
            "match_duration_min",
            "buffer_min",
            "min_rest_min",
            "num_groups",
            "teams_per_group",
            "advancing_per_group",
            "best_of_count",
            "win_points",
            "draw_points",
            "loss_points",
            "is_published",
            "is_active",
            "config",
            "registration_count",
        ]

    def get_registration_count(self, obj):
        return obj.registrations.filter(status="APPROVED", is_eligible=True).count()


class SportViewSet(viewsets.ModelViewSet):
    queryset = Sport.objects.all().prefetch_related("stat_definitions")
    serializer_class = SportSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["is_active", "competition_type", "scoring_type"]
    search_fields = ["name", "description"]

    def perform_create(self, serializer):
        sport = serializer.save()
        record_audit(
            actor=self.request.user,
            action="SPORT_CREATED",
            entity_type="Sport",
            entity_id=sport.id,
            summary=f"Added dynamic sport {sport.name}.",
            request=self.request,
        )


class StatDefinitionViewSet(viewsets.ModelViewSet):
    queryset = StatDefinition.objects.select_related("sport").all()
    serializer_class = StatDefinitionSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["sport", "scope", "is_leaderboard"]


class SportCategoryViewSet(viewsets.ModelViewSet):
    queryset = SportCategory.objects.select_related("sport", "tournament").all()
    serializer_class = SportCategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["tournament", "sport", "category", "tournament_format", "is_published", "is_active"]
    search_fields = ["name", "sport__name"]
