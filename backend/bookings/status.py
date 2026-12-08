"""Booking status transitions and the rules for who may perform them.

All permission and transition checks live here, not in views.
"""
from django.db import transaction
from django.utils import timezone

from accounts.models import User

from .models import Booking, BookingEvent

Status = Booking.Status

TRANSITIONS = {
    Status.CREATED: {Status.CONFIRMED, Status.CANCELLED},
    Status.CONFIRMED: {Status.COMPLETED, Status.CANCELLED},
    Status.COMPLETED: set(),
    Status.CANCELLED: set(),
}

# Roles allowed to move a booking INTO the given status.
# Ownership (own booking / assigned mechanic) is enforced by the queryset.
ALLOWED_ROLES = {
    Status.CONFIRMED: {User.Role.MECHANIC, User.Role.ADMIN},
    Status.COMPLETED: {User.Role.MECHANIC, User.Role.ADMIN},
    Status.CANCELLED: {User.Role.CLIENT, User.Role.MECHANIC, User.Role.ADMIN},
}


class BookingStatusError(Exception):
    default_message = ""

    def __init__(self, message=None):
        super().__init__(message or self.default_message)


class BookingNotFound(BookingStatusError):
    default_message = "Бронь не найдена"


class TransitionForbidden(BookingStatusError):
    default_message = "Ваша роль не может выполнить это действие"


class InvalidTransition(BookingStatusError):
    default_message = "Недопустимый переход статуса"


def visible_bookings(actor):
    """Bookings the actor is allowed to see (no row locks).

    Objects outside this queryset must be reported as 404.
    """
    queryset = Booking.objects.all()
    if actor.role == User.Role.ADMIN:
        return queryset
    if actor.role == User.Role.CLIENT:
        return queryset.filter(client=actor)
    if actor.role == User.Role.MECHANIC:
        return queryset.filter(mechanic__user=actor)
    return queryset.none()


def _visible_bookings(actor):
    """Locked queryset of bookings the actor is allowed to see."""
    return visible_bookings(actor).select_for_update(of=("self",))


def change_status(*, booking_id, actor, to_status, note=None):
    """Move a booking to `to_status` and write a BookingEvent atomically."""
    with transaction.atomic():
        try:
            booking = _visible_bookings(actor).get(pk=booking_id)
        except Booking.DoesNotExist:
            raise BookingNotFound()

        allowed_roles = ALLOWED_ROLES.get(to_status)
        if allowed_roles is not None and actor.role not in allowed_roles:
            raise TransitionForbidden()

        if to_status not in TRANSITIONS.get(booking.status, set()):
            raise InvalidTransition(
                f"Нельзя перейти из «{booking.status}» в «{to_status}»"
            )

        if (
            to_status == Status.CANCELLED
            and actor.role == User.Role.CLIENT
            and booking.start_at <= timezone.now()
        ):
            raise TransitionForbidden(
                "Клиент может отменить бронь только до её начала"
            )

        from_status = booking.status
        booking.status = to_status
        booking.save(update_fields=["status", "updated_at"])
        BookingEvent.objects.create(
            booking=booking,
            actor=actor,
            from_status=from_status,
            to_status=to_status,
            note=note or None,
        )
        return booking
