from rest_framework.generics import ListAPIView

from accounts.permissions import IsAdminRole

from .models import BookingEvent
from .serializers import AdminBookingEventSerializer


class AdminEventListView(ListAPIView):
    """GET /api/admin/events/?page= — paginated journal of booking events."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminBookingEventSerializer

    def get_queryset(self):
        return BookingEvent.objects.select_related(
            "actor", "booking__mechanic", "booking__service"
        ).order_by("-created_at", "-id")
