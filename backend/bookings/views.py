from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsClient

from .serializers import BookingCreateSerializer, BookingSerializer
from .services import SlotTakenError, create_booking


class SlotTaken(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Это время у механика уже занято"
    default_code = "slot_taken"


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
