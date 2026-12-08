from django.db.models import ProtectedError
from rest_framework import status, viewsets
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from accounts.permissions import IsAdminRole

from .models import Mechanic, Service
from .serializers import AdminMechanicSerializer, AdminServiceSerializer


class ProtectedDeleteMixin:
    """Return 409 instead of a 500 when bookings reference the object."""

    protected_message = "This object is used by bookings. Deactivate it instead."

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": self.protected_message},
                status=status.HTTP_409_CONFLICT,
            )


class AdminServiceViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """/api/admin/services/ — full CRUD, includes inactive services."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminServiceSerializer
    queryset = Service.objects.order_by("id")
    filter_backends = [SearchFilter]
    search_fields = ("name",)
    protected_message = (
        "This service is used by bookings. Set is_active to false instead."
    )


class AdminMechanicViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """/api/admin/mechanics/ — full CRUD, includes inactive mechanics."""

    permission_classes = [IsAdminRole]
    serializer_class = AdminMechanicSerializer
    queryset = Mechanic.objects.prefetch_related("services").order_by("id")
    filter_backends = [SearchFilter]
    search_fields = ("name", "specialization")
    protected_message = (
        "This mechanic has bookings. Set is_active to false instead."
    )
