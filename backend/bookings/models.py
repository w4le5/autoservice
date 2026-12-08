from django.conf import settings
from django.db import models


class Booking(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    mechanic = models.ForeignKey(
        "catalog.Mechanic",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
    )
    # Snapshot of the service price at booking time.
    price = models.DecimalField(max_digits=10, decimal_places=2)
    comment = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bookings"
        indexes = [
            models.Index(
                fields=["mechanic", "start_at"],
                name="bookings_mechanic_start_idx",
            ),
            models.Index(
                fields=["client", "start_at"],
                name="bookings_client_start_idx",
            ),
            models.Index(fields=["status"], name="bookings_status_idx"),
        ]

    def __str__(self):
        return f"Booking #{self.pk} ({self.status})"


class BookingEvent(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="booking_events",
    )
    # NULL for the very first event (booking creation).
    from_status = models.CharField(max_length=20, null=True, blank=True)
    to_status = models.CharField(max_length=20)
    note = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "booking_events"

    def __str__(self):
        return f"Booking #{self.booking_id}: {self.from_status} -> {self.to_status}"
