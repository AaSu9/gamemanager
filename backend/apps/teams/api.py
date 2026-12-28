from rest_framework import serializers, viewsets

from apps.accounts.permissions import IsAdminOrReadOnly, IsAdminRole
from apps.teams.models import Registration, Team, TeamMember


class TeamMemberPublicSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="participant.full_name", read_only=True)

    class Meta:
        model = TeamMember
        fields = ["id", "full_name", "jersey_number", "role", "position"]


class TeamMemberAdminSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="participant.full_name", read_only=True)
    student_id = serializers.CharField(source="participant.student_id", read_only=True)

    class Meta:
        model = TeamMember
        fields = ["id", "team", "participant", "full_name", "student_id", "jersey_number", "role", "position"]


class TeamSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_color = serializers.CharField(source="department.color", read_only=True)
    sport_category_name = serializers.CharField(source="sport_category.name", read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id",
            "code",
            "name",
            "tournament",
            "department",
            "department_name",
            "department_code",
            "department_color",
            "sport_category",
            "sport_category_name",
            "logo_url",
            "captain",
            "registration_status",
            "is_eligible",
            "is_active",
            "seed",
            "member_count",
        ]

    def get_member_count(self, obj):
        return obj.members.count()


class RegistrationSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    team_name = serializers.CharField(source="team.name", read_only=True)
    participant_name = serializers.CharField(source="participant.full_name", read_only=True)
    department_code = serializers.SerializerMethodField()

    class Meta:
        model = Registration
        fields = [
            "id",
            "tournament",
            "sport_category",
            "team",
            "team_name",
            "participant",
            "participant_name",
            "display_name",
            "department_code",
            "seed",
            "status",
            "is_eligible",
            "notes",
        ]

    def get_department_code(self, obj):
        if obj.team_id:
            return obj.team.department.code
        if obj.participant_id:
            return obj.participant.department.code
        return ""


class TeamViewSet(viewsets.ModelViewSet):
    queryset = Team.objects.select_related("department", "sport_category", "tournament").all()
    serializer_class = TeamSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["tournament", "sport_category", "department", "registration_status", "is_active"]
    search_fields = ["name", "code", "department__name"]


class TeamMemberViewSet(viewsets.ModelViewSet):
    queryset = TeamMember.objects.select_related("team", "participant").all()
    permission_classes = [IsAdminRole]
    filterset_fields = ["team", "participant", "role"]
    serializer_class = TeamMemberAdminSerializer


class RegistrationViewSet(viewsets.ModelViewSet):
    queryset = Registration.objects.select_related(
        "team__department", "participant__department", "sport_category", "tournament"
    ).all()
    serializer_class = RegistrationSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["tournament", "sport_category", "status", "is_eligible"]
    search_fields = ["team__name", "participant__full_name"]
