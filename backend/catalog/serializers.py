from rest_framework import serializers

from bookings.models import Booking

from .models import Mechanic, Service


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
