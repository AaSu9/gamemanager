from django.db import transaction
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole
from apps.core.services import record_audit
from apps.participants.models import Participant, ParticipantReconciliationLog
from apps.teams.models import Registration, TeamMember


class ParticipantAdminSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    sports_count = serializers.SerializerMethodField()

    class Meta:
        model = Participant
        fields = [
            "id",
            "student_id",
            "full_name",
            "department",
            "department_name",
            "department_code",
            "gender",
            "semester",
            "email",
            "phone",
            "is_active",
            "notes",
            "sports_count",
            "created_at",
        ]

    def get_sports_count(self, obj):
        cats = set(
            obj.registrations.values_list("sport_category_id", flat=True)
        )
        cats.update(
            obj.team_memberships.values_list("team__sport_category_id", flat=True)
        )
        return len(cats)


class ParticipantViewSet(viewsets.ModelViewSet):
    """
    Strictly Admin-only because Participant holds private student contact info.
    Public APIs never expose this ViewSet.
    """

    queryset = Participant.objects.select_related("department").all()
    serializer_class = ParticipantAdminSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["department", "gender", "is_active"]
    search_fields = ["student_id", "full_name", "email"]

    @action(detail=True, methods=["post"])
    def reconcile(self, request, pk=None):
        """Merge a duplicate participant into this primary central identity."""
        primary = self.get_object()
        duplicate_id = request.data.get("duplicate_id")
        reason = request.data.get("reason", "Duplicate student identity merged")
        if not duplicate_id or str(duplicate_id) == str(primary.id):
            return Response(
                {"detail": "Provide a valid different duplicate_id."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            dup = Participant.objects.get(id=duplicate_id)
        except Participant.DoesNotExist:
            return Response({"detail": "Duplicate participant not found."}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            for tm in TeamMember.objects.filter(participant=dup):
                if not TeamMember.objects.filter(team=tm.team, participant=primary).exists():
                    tm.participant = primary
                    tm.save(update_fields=["participant"])
                else:
                    tm.delete()
            for reg in Registration.objects.filter(participant=dup):
                if not Registration.objects.filter(
                    sport_category=reg.sport_category, participant=primary
                ).exists():
                    reg.participant = primary
                    reg.save(update_fields=["participant"])
                else:
                    reg.delete()

            ParticipantReconciliationLog.objects.create(
                primary_student_id=primary.student_id,
                merged_student_id=dup.student_id,
                merged_name=dup.full_name,
                performed_by=request.user,
                reason=reason,
            )
            record_audit(
                actor=request.user,
                action="PARTICIPANT_RECONCILED",
                entity_type="Participant",
                entity_id=primary.id,
                summary=f"Merged duplicate {dup.full_name} ({dup.student_id}) into {primary.full_name} ({primary.student_id}).",
                request=request,
            )
            dup.delete()

        return Response(self.get_serializer(primary).data)
