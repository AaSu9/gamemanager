from rest_framework import serializers, viewsets

from apps.accounts.permissions import IsAdminOrReadOnly
from apps.venues.models import Venue, VenueAvailability


class VenueAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = VenueAvailability
        fields = ["id", "venue", "date", "start_time", "end_time", "is_available", "note"]


class VenueSerializer(serializers.ModelSerializer):
    compatible_sport_names = serializers.StringRelatedField(
        source="compatible_sports", many=True, read_only=True
    )

    class Meta:
        model = Venue
        fields = [
            "id",
            "name",
            "code",
            "venue_type",
            "location",
            "capacity",
            "compatible_sports",
            "compatible_sport_names",
            "open_time",
            "close_time",
            "under_maintenance",
            "restrictions",
            "is_active",
        ]


class VenueViewSet(viewsets.ModelViewSet):
    queryset = Venue.objects.prefetch_related("compatible_sports").all()
    serializer_class = VenueSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["venue_type", "under_maintenance", "is_active"]
    search_fields = ["name", "code", "location"]


class VenueAvailabilityViewSet(viewsets.ModelViewSet):
    queryset = VenueAvailability.objects.select_related("venue").all()
    serializer_class = VenueAvailabilitySerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["venue", "date", "is_available"]
