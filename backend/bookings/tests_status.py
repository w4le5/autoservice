from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from catalog.models import Mechanic, Service

from .models import Booking, BookingEvent
from .status import change_status


class BookingStatusTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client_user = User.objects.create_user(
            username="client1", password="pw", role=User.Role.CLIENT
        )
        cls.other_client = User.objects.create_user(
            username="client2", password="pw", role=User.Role.CLIENT
        )
        cls.mechanic_user = User.objects.create_user(
            username="mech1", password="pw", role=User.Role.MECHANIC
        )
        cls.other_mechanic_user = User.objects.create_user(
            username="mech2", password="pw", role=User.Role.MECHANIC
        )
        cls.admin_user = User.objects.create_user(
            username="admin1", password="pw", role=User.Role.ADMIN
        )
        cls.mechanic = Mechanic.objects.create(
            user=cls.mechanic_user, name="Mech One", specialization="Engine"
        )
        cls.other_mechanic = Mechanic.objects.create(
            user=cls.other_mechanic_user, name="Mech Two", specialization="Brakes"
        )
        cls.service = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )

    def _booking(self, status=Booking.Status.CREATED, start_in=timedelta(days=1)):
        start = timezone.now() + start_in
        return Booking.objects.create(
            client=self.client_user,
            mechanic=self.mechanic,
            service=self.service,
            start_at=start,
            end_at=start + timedelta(minutes=60),
            status=status,
            price=self.service.price,
        )

    def _post_status(self, user, booking_id, status, note=None):
        self.client.force_authenticate(user)
        body = {"status": status}
        if note is not None:
            body["note"] = note
        return self.client.post(
            f"/api/bookings/{booking_id}/status/", body, format="json"
        )

    def test_mechanic_confirms_and_event_is_logged(self):
        booking = self._booking()
        response = self._post_status(
            self.mechanic_user, booking.id, "confirmed", note="ok"
        )
        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        event = BookingEvent.objects.get(booking=booking)
        self.assertEqual(event.actor, self.mechanic_user)
        self.assertEqual(event.from_status, "created")
        self.assertEqual(event.to_status, "confirmed")
        self.assertEqual(event.note, "ok")

    def test_admin_can_confirm_any_booking(self):
        booking = self._booking()
        response = self._post_status(self.admin_user, booking.id, "confirmed")
        self.assertEqual(response.status_code, 200)

    def test_completed_to_cancelled_returns_409(self):
        booking = self._booking(status=Booking.Status.COMPLETED)
        response = self._post_status(self.mechanic_user, booking.id, "cancelled")
        self.assertEqual(response.status_code, 409)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.COMPLETED)
        self.assertFalse(BookingEvent.objects.filter(booking=booking).exists())

    def test_created_to_completed_returns_409(self):
        booking = self._booking()
        response = self._post_status(self.mechanic_user, booking.id, "completed")
        self.assertEqual(response.status_code, 409)

    def test_client_cannot_complete_returns_403(self):
        booking = self._booking(status=Booking.Status.CONFIRMED)
        response = self._post_status(self.client_user, booking.id, "completed")
        self.assertEqual(response.status_code, 403)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)

    def test_other_mechanic_gets_404(self):
        booking = self._booking()
        response = self._post_status(
            self.other_mechanic_user, booking.id, "confirmed"
        )
        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CREATED)

    def test_other_client_gets_404(self):
        booking = self._booking()
        response = self._post_status(self.other_client, booking.id, "cancelled")
        self.assertEqual(response.status_code, 404)

    def test_event_write_failure_keeps_status(self):
        booking = self._booking()
        with patch.object(BookingEvent, "save", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                change_status(
                    booking_id=booking.id,
                    actor=self.mechanic_user,
                    to_status=Booking.Status.CONFIRMED,
                )
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CREATED)
        self.assertFalse(BookingEvent.objects.filter(booking=booking).exists())

    def test_client_cancel_endpoint_before_start(self):
        booking = self._booking()
        self.client.force_authenticate(self.client_user)
        response = self.client.post(
            f"/api/bookings/{booking.id}/cancel/",
            {"note": "changed plans"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        event = BookingEvent.objects.get(booking=booking)
        self.assertEqual(event.actor, self.client_user)
        self.assertEqual(event.note, "changed plans")

    def test_client_cannot_cancel_after_start_returns_403(self):
        booking = self._booking(start_in=timedelta(hours=-1))
        self.client.force_authenticate(self.client_user)
        response = self.client.post(f"/api/bookings/{booking.id}/cancel/")
        self.assertEqual(response.status_code, 403)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CREATED)

    def test_cancel_endpoint_is_client_only(self):
        booking = self._booking()
        self.client.force_authenticate(self.mechanic_user)
        response = self.client.post(f"/api/bookings/{booking.id}/cancel/")
        self.assertEqual(response.status_code, 403)

    def test_status_requires_auth(self):
        booking = self._booking()
        response = self.client.post(
            f"/api/bookings/{booking.id}/status/",
            {"status": "confirmed"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)
