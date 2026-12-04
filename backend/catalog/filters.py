import django_filters

from .models import Mechanic


class MechanicFilter(django_filters.FilterSet):
    """`?service=<id>` keeps mechanics who offer the given service."""

    service = django_filters.NumberFilter(field_name="mechanic_services__service_id")

    class Meta:
        model = Mechanic
        fields = ["service"]
