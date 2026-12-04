from datetime import datetime, time, timedelta

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.filters import SearchFilter
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking

from .filters import MechanicFilter
from .models import Mechanic, MechanicService, Service
from .serializers import BusySlotSerializer, MechanicSerializer, ServiceSerializer


class ServiceListView(ListAPIView):
    """Active services. Not paginated: used for filter dropdowns."""

    serializer_class = ServiceSerializer
    permission_classes = [AllowAny]
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        return Service.objects.filter(is_active=True).order_by("name", "id")


class ActiveMechanicQuerysetMixin:
    """Active mechanics with their active services prefetched."""

    def get_queryset(self):
        links = (
            MechanicService.objects.filter(service__is_active=True)
            .select_related("service")
            .order_by("service__name", "service_id")
        )
        return (
            Mechanic.objects.filter(is_active=True)
            .prefetch_related(
                Prefetch(
                    "mechanic_services",
                    queryset=links,
                    to_attr="active_service_links",
                )
            )
            .order_by("name", "id")
        )


class MechanicListView(ActiveMechanicQuerysetMixin, ListAPIView):
    """Active mechanics: search, filter by service, server-side pagination."""

    serializer_class = MechanicSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_class = MechanicFilter
    search_fields = ["name", "specialization"]


class MechanicDetailView(ActiveMechanicQuerysetMixin, RetrieveAPIView):
    """Mechanic card with services and image_url."""

    serializer_class = MechanicSerializer
    permission_classes = [AllowAny]
    filter_backends = []
    pagination_class = None


class MechanicBusyView(APIView):
    """Busy intervals of active bookings (created, confirmed) for one day."""

    permission_classes = [IsAuthenticated]

    BUSY_STATUSES = (Booking.Status.CREATED, Booking.Status.CONFIRMED)

    def get(self, request, pk):
        mechanic = get_object_or_404(Mechanic, pk=pk, is_active=True)

        raw_date = request.query_params.get("date")
        if not raw_date:
            return Response(
                {"detail": "Query parameter 'date' is required (YYYY-MM-DD)."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            day = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"detail": "Invalid date. Use the YYYY-MM-DD format."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        day_start = timezone.make_aware(datetime.combine(day, time.min))
        day_end = day_start + timedelta(days=1)

        bookings = Booking.objects.filter(
            mechanic=mechanic,
            status__in=self.BUSY_STATUSES,
            start_at__lt=day_end,
            end_at__gt=day_start,
        ).order_by("start_at", "id")

        return Response(BusySlotSerializer(bookings, many=True).data)
