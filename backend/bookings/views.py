from datetime import datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsClient, IsMechanic

from .models import Booking
from .serializers import (
    BookingCreateSerializer,
    BookingSerializer,
    BookingStatusSerializer,
)
from .services import SlotTakenError, create_booking
from .status import (
    BookingNotFound,
    InvalidTransition,
    TransitionForbidden,
    change_status,
    visible_bookings,
)


class SlotTaken(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Это время у механика уже занято"
    default_code = "slot_taken"


class InvalidStatusTransition(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Недопустимый переход статуса"
    default_code = "invalid_transition"


def apply_status_change(request, pk, to_status, note):
    """Run change_status and translate its errors into HTTP errors."""
    try:
        booking = change_status(
            booking_id=pk, actor=request.user, to_status=to_status, note=note
        )
    except BookingNotFound as exc:
        raise NotFound(str(exc))
    except TransitionForbidden as exc:
        raise PermissionDenied(str(exc))
    except InvalidTransition as exc:
        raise InvalidStatusTransition(str(exc))
    return Response(BookingSerializer(booking).data, status=status.HTTP_200_OK)


class BookingStatusView(APIView):
    """POST /api/bookings/{id}/status/ — change status (rules in status.py)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        serializer = BookingStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return apply_status_change(
            request,
            pk,
            serializer.validated_data["status"],
            serializer.validated_data.get("note"),
        )


class BookingCancelView(APIView):
    """POST /api/bookings/{id}/cancel/ — client cancels own booking."""

    permission_classes = [IsClient]

    def post(self, request, pk):
        serializer = BookingStatusSerializer(
            data={"status": Booking.Status.CANCELLED, "note": request.data.get("note")}
        )
        serializer.is_valid(raise_exception=True)
        return apply_status_change(
            request,
            pk,
            Booking.Status.CANCELLED,
            serializer.validated_data.get("note"),
        )


class BookingCreateView(APIView):
    """POST /api/bookings/ — create a booking (client role only)."""

    permission_classes = [IsClient]

    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            booking = create_booking(client=request.user, **serializer.validated_data)
        except SlotTakenError:
            raise SlotTaken()
        return Response(
            BookingSerializer(booking).data, status=status.HTTP_201_CREATED
        )


class MyBookingsPagination(PageNumberPagination):
    page_size = 10


class MyBookingListView(ListAPIView):
    """GET /api/bookings/my/?scope=current|history — the client's bookings.

    current: created/confirmed and starting in the future.
    history: everything else.
    """

    permission_classes = [IsClient]
    serializer_class = BookingSerializer
    pagination_class = MyBookingsPagination

    def get_queryset(self):
        scope = self.request.query_params.get("scope", "current")
        if scope not in ("current", "history"):
            raise ValidationError(
                {"scope": "Допустимые значения: current, history"}
            )

        queryset = visible_bookings(self.request.user)
        is_current = Q(
            status__in=[Booking.Status.CREATED, Booking.Status.CONFIRMED],
            start_at__gt=timezone.now(),
        )
        if scope == "current":
            return queryset.filter(is_current).order_by("start_at", "id")
        return queryset.exclude(is_current).order_by("-start_at", "-id")


class BookingDetailView(RetrieveAPIView):
    """GET /api/bookings/{id}/ — 404 if the booking is not visible to the user."""

    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return visible_bookings(self.request.user)


class StaffBookingListView(ListAPIView):
    """GET /api/staff/bookings/?date=YYYY-MM-DD — the mechanic's bookings for a day."""

    permission_classes = [IsMechanic]
    serializer_class = BookingSerializer
    pagination_class = None

    def _parse_day(self):
        raw = self.request.query_params.get("date")
        try:
            day = parse_date(raw) if raw else None
        except ValueError:
            day = None
        if day is None:
            raise ValidationError(
                {"date": "Укажите корректную дату в формате YYYY-MM-DD"}
            )
        return day

    def get_queryset(self):
        day = self._parse_day()
        tz = timezone.get_current_timezone()
        day_start = timezone.make_aware(datetime.combine(day, time.min), tz)
        day_end = timezone.make_aware(
            datetime.combine(day + timedelta(days=1), time.min), tz
        )
        return visible_bookings(self.request.user).filter(
            start_at__gte=day_start, start_at__lt=day_end
        ).order_by("start_at", "id")
