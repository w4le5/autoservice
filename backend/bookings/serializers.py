from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from catalog.models import Mechanic, MechanicService, Service

from .models import Booking, BookingEvent


class BookingCreateSerializer(serializers.Serializer):
    """Input for POST /api/bookings/.

    Only these fields are read from the body. `client`, `end_at`, `price`
    and anything else are ignored: the server decides them.
    """

    mechanic = serializers.PrimaryKeyRelatedField(
        queryset=Mechanic.objects.filter(is_active=True)
    )
    service = serializers.PrimaryKeyRelatedField(
        queryset=Service.objects.filter(is_active=True)
    )
    start_at = serializers.DateTimeField()
    comment = serializers.CharField(
        required=False, allow_null=True, allow_blank=True
    )

    def validate_start_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Start time must be in the future.")
        return value

    def validate(self, attrs):
        offered = MechanicService.objects.filter(
            mechanic=attrs["mechanic"], service=attrs["service"]
        ).exists()
        if not offered:
            raise serializers.ValidationError(
                {"service": "This mechanic does not offer the selected service."}
            )
        return attrs


class BookingStatusSerializer(serializers.Serializer):
    """Input for POST /api/bookings/{id}/status/ and .../cancel/."""

    status = serializers.ChoiceField(choices=Booking.Status.choices)
    note = serializers.CharField(
        required=False, allow_null=True, allow_blank=True
    )


class BookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = (
            "id",
            "client",
            "mechanic",
            "service",
            "start_at",
            "end_at",
            "status",
            "price",
            "comment",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class EventActorSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ("id", "username", "role")
        read_only_fields = fields


class AdminBookingEventSerializer(serializers.ModelSerializer):
    """One row of the action journal: who, when, which booking, from -> to."""

    actor = EventActorSerializer(read_only=True)
    mechanic = serializers.CharField(source="booking.mechanic.name", read_only=True)
    service = serializers.CharField(source="booking.service.name", read_only=True)

    class Meta:
        model = BookingEvent
        fields = (
            "id",
            "booking",
            "actor",
            "mechanic",
            "service",
            "from_status",
            "to_status",
            "note",
            "created_at",
        )
        read_only_fields = fields
