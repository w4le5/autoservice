from datetime import timedelta

from django.db import transaction

from catalog.models import Mechanic

from .models import Booking, BookingEvent

ACTIVE_STATUSES = (Booking.Status.CREATED, Booking.Status.CONFIRMED)


class SlotTakenError(Exception):
    """The mechanic already has an active booking overlapping the interval."""


def create_booking(*, client, mechanic, service, start_at, comment=None):
    """Create a booking, protecting the mechanic's schedule from double booking.

    The mechanic row is locked first, so concurrent requests for the same
    mechanic are serialized and the overlap check below is reliable.
    """
    with transaction.atomic():
        locked_mechanic = Mechanic.objects.select_for_update().get(pk=mechanic.pk)

        end_at = start_at + timedelta(minutes=service.duration_min)

        overlap_exists = Booking.objects.filter(
            mechanic=locked_mechanic,
            status__in=ACTIVE_STATUSES,
            start_at__lt=end_at,
            end_at__gt=start_at,
        ).exists()
        if overlap_exists:
            raise SlotTakenError()

        booking = Booking.objects.create(
            client=client,
            mechanic=locked_mechanic,
            service=service,
            start_at=start_at,
            end_at=end_at,
            status=Booking.Status.CREATED,
            price=service.price,
            comment=comment,
        )
        BookingEvent.objects.create(
            booking=booking,
            actor=client,
            from_status=None,
            to_status=Booking.Status.CREATED,
        )
    return booking
