"""Admin mechanic-load report: JSON and CSV.

GET /api/admin/reports/load/?from=YYYY-MM-DD&to=YYYY-MM-DD
GET /api/admin/reports/load.csv?from=YYYY-MM-DD&to=YYYY-MM-DD

Counts are computed per mechanic in one SQL aggregation over the
half-open period [from, to), based on the booking's `start_at`.
"""
import csv
from datetime import date, datetime, time

from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from catalog.models import Mechanic

from .models import Booking

# Query name of the reverse relation Mechanic -> Booking (depends on the
# `related_name` declared on Booking.mechanic).
BOOKINGS = Booking._meta.get_field("mechanic").related_query_name()

CSV_COLUMNS = ("mechanic_id", "mechanic_name", "total_bookings", "cancelled_bookings")


def _parse_date(params, name):
    raw = params.get(name)
    if not raw:
        raise ValidationError({name: "This query parameter is required (YYYY-MM-DD)."})
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise ValidationError({name: "Invalid date, expected format YYYY-MM-DD."})


def _day_start(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def _parse_period(request):
    date_from = _parse_date(request.query_params, "from")
    date_to = _parse_date(request.query_params, "to")
    if date_to <= date_from:
        raise ValidationError({"to": "`to` must be later than `from`."})
    return date_from, date_to


def _load_rows(date_from, date_to):
    in_period = Q(
        **{
            f"{BOOKINGS}__start_at__gte": _day_start(date_from),
            f"{BOOKINGS}__start_at__lt": _day_start(date_to),
        }
    )
    cancelled = in_period & Q(**{f"{BOOKINGS}__status": Booking.Status.CANCELLED})
    return list(
        Mechanic.objects.annotate(
            total_bookings=Count(BOOKINGS, filter=in_period),
            cancelled_bookings=Count(BOOKINGS, filter=cancelled),
        )
        .order_by("name", "id")
        .values("id", "name", "total_bookings", "cancelled_bookings")
    )


def _csv_safe(value):
    """Neutralise spreadsheet formula injection in text cells."""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


class MechanicLoadReportView(APIView):
    """JSON report: total and cancelled bookings per mechanic."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        date_from, date_to = _parse_period(request)
        rows = _load_rows(date_from, date_to)
        return Response(
            {
                "from": date_from.isoformat(),
                "to": date_to.isoformat(),
                "results": [
                    {
                        "mechanic_id": row["id"],
                        "mechanic_name": row["name"],
                        "total_bookings": row["total_bookings"],
                        "cancelled_bookings": row["cancelled_bookings"],
                    }
                    for row in rows
                ],
            }
        )


class MechanicLoadReportCsvView(APIView):
    """The same report as a CSV attachment."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        date_from, date_to = _parse_period(request)
        rows = _load_rows(date_from, date_to)

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="load_{date_from.isoformat()}_{date_to.isoformat()}.csv"'
        )
        writer = csv.writer(response)
        writer.writerow(CSV_COLUMNS)
        for row in rows:
            writer.writerow(
                [
                    row["id"],
                    _csv_safe(row["name"]),
                    row["total_bookings"],
                    row["cancelled_bookings"],
                ]
            )
        return response
