from django.contrib.auth import get_user_model
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from .permissions import IsAdminRole
from .serializers import AdminUserUpdateSerializer, UserSerializer

User = get_user_model()


class AdminUserViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """/api/admin/users/ — list with search + pagination, PATCH role / is_active.

    `PATCH users/{id}/` accepts `role` and/or `is_active`.
    `PATCH users/{id}/role/` and `PATCH users/{id}/block/` are narrower aliases.
    """

    permission_classes = [IsAdminRole]
    serializer_class = UserSerializer
    queryset = User.objects.order_by("id")
    filter_backends = [SearchFilter]
    search_fields = ("username", "email", "first_name", "last_name")
    http_method_names = ["get", "patch", "head", "options"]

    def _update(self, request, fields):
        user = self.get_object()
        data = {name: request.data[name] for name in fields if name in request.data}
        if not data:
            raise ValidationError(
                {"detail": f"Provide at least one of: {', '.join(fields)}."}
            )
        serializer = AdminUserUpdateSerializer(
            user,
            data=data,
            partial=True,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(user).data)

    def partial_update(self, request, *args, **kwargs):
        return self._update(request, ("role", "is_active"))

    @action(detail=True, methods=["patch"], url_path="role")
    def role(self, request, pk=None):
        return self._update(request, ("role",))

    @action(detail=True, methods=["patch"], url_path="block")
    def block(self, request, pk=None):
        return self._update(request, ("is_active",))
