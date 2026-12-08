from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsClient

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
