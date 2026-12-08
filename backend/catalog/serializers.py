from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from bookings.models import Booking

from .models import Mechanic, Service

User = get_user_model()


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ("id", "name", "duration_min", "price")


class MechanicSerializer(serializers.ModelSerializer):
    services = serializers.SerializerMethodField()

    class Meta:
        model = Mechanic
        fields = (
            "id",
            "name",
            "specialization",
            "bio",
            "image_url",
            "services",
        )

    def get_services(self, obj):
        links = getattr(obj, "active_service_links", None)
        if links is None:
            links = obj.mechanic_services.select_related("service").filter(
                service__is_active=True
            )
        return ServiceSerializer([link.service for link in links], many=True).data


class BusySlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ("start_at", "end_at")


class AdminServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ("id", "name", "duration_min", "price", "is_active")


class AdminMechanicSerializer(serializers.ModelSerializer):
    """Admin view of a mechanic: all linked services are returned (read),
    and `service_ids` replaces the set of offered services (write)."""

    services = AdminServiceSerializer(many=True, read_only=True)
    service_ids = serializers.PrimaryKeyRelatedField(
        queryset=Service.objects.all(),
        many=True,
        write_only=True,
        required=False,
    )

    class Meta:
        model = Mechanic
        fields = (
            "id",
            "user",
            "name",
            "specialization",
            "bio",
            "image_url",
            "is_active",
            "services",
            "service_ids",
        )

    def validate_user(self, value):
        if value is not None and value.role != User.Role.MECHANIC:
            raise serializers.ValidationError(
                "The linked user must have the mechanic role."
            )
        return value

    def create(self, validated_data):
        service_ids = validated_data.pop("service_ids", None)
        with transaction.atomic():
            mechanic = super().create(validated_data)
            if service_ids is not None:
                mechanic.services.set(service_ids)
        return mechanic

    def update(self, instance, validated_data):
        service_ids = validated_data.pop("service_ids", None)
        with transaction.atomic():
            mechanic = super().update(instance, validated_data)
            if service_ids is not None:
                mechanic.services.set(service_ids)
        return mechanic
