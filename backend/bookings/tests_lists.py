from datetime import datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from catalog.models import Mechanic, Service

from .models import Booking


class BookingListPermissionTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client_a = User.objects.create_user(
            username="client_a", password="pw", role=User.Role.CLIENT
        )
        cls.client_b = User.objects.create_user(
            username="client_b", password="pw", role=User.Role.CLIENT
        )
        cls.mech_user_1 = User.objects.create_user(
            username="mech1", password="pw", role=User.Role.MECHANIC
        )
        cls.mech_user_2 = User.objects.create_user(
            username="mech2", password="pw", role=User.Role.MECHANIC
        )
        cls.admin = User.objects.create_user(
            username="admin1", password="pw", role=User.Role.ADMIN
        )
        cls.mechanic_1 = Mechanic.objects.create(
            user=cls.mech_user_1, name="Mech One", specialization="Engine"
        )
        cls.mechanic_2 = Mechanic.objects.create(
            user=cls.mech_user_2, name="Mech Two", specialization="Brakes"
        )
        cls.service = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )

    def _booking(
        self, client, mechanic, start, status=Booking.Status.CREATED
    ):
        return Booking.objects.create(
            client=client,
            mechanic=mechanic,
            service=self.service,
            start_at=start,
            end_at=start + timedelta(hours=1),
            status=status,
            price=self.service.price,
        )

    def _future(self, days=1):
        return timezone.now() + timedelta(days=days)

    # --- GET /api/bookings/{id}/ -------------------------------------

    def test_client_cannot_view_other_clients_booking_returns_404(self):
        booking = self._booking(self.client_b, self.mechanic_1, self._future())
        self.client.force_authenticate(self.client_a)
        response = self.client.get(f"/api/bookings/{booking.id}/")
        self.assertEqual(response.status_code, 404)

    def test_client_views_own_booking(self):
        booking = self._booking(self.client_a, self.mechanic_1, self._future())
        self.client.force_authenticate(self.client_a)
        response = self.client.get(f"/api/bookings/{booking.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], booking.id)

    def test_mechanic_views_only_own_booking(self):
        own = self._booking(self.client_a, self.mechanic_1, self._future())
        foreign = self._booking(self.client_a, self.mechanic_2, self._future(2))
        self.client.force_authenticate(self.mech_user_1)
        self.assertEqual(self.client.get(f"/api/bookings/{own.id}/").status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/bookings/{foreign.id}/").status_code, 404
        )

    def test_admin_views_any_booking(self):
        booking = self._booking(self.client_b, self.mechanic_2, self._future())
        self.client.force_authenticate(self.admin)
        response = self.client.get(f"/api/bookings/{booking.id}/")
        self.assertEqual(response.status_code, 200)

    def test_detail_requires_auth(self):
        booking = self._booking(self.client_a, self.mechanic_1, self._future())
        response = self.client.get(f"/api/bookings/{booking.id}/")
        self.assertEqual(response.status_code, 401)

    # --- cancel somebody else's booking ------------------------------

    def test_client_cannot_cancel_other_clients_booking_returns_404(self):
        booking = self._booking(self.client_b, self.mechanic_1, self._future())
        self.client.force_authenticate(self.client_a)
        response = self.client.post(f"/api/bookings/{booking.id}/cancel/")
        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CREATED)

    # --- GET /api/bookings/my/ ---------------------------------------

    def test_my_current_and_history_scopes(self):
        upcoming = self._booking(self.client_a, self.mechanic_1, self._future(2))
        upcoming_confirmed = self._booking(
            self.client_a,
            self.mechanic_1,
            self._future(3),
            status=Booking.Status.CONFIRMED,
        )
        past = self._booking(
            self.client_a,
            self.mechanic_1,
            self._future(-2),
            status=Booking.Status.COMPLETED,
        )
        past_created = self._booking(
            self.client_a, self.mechanic_1, self._future(-3)
        )
        cancelled = self._booking(
            self.client_a,
            self.mechanic_1,
            self._future(4),
            status=Booking.Status.CANCELLED,
        )
        other = self._booking(self.client_b, self.mechanic_1, self._future(5))

        self.client.force_authenticate(self.client_a)

        current = self.client.get("/api/bookings/my/?scope=current")
        self.assertEqual(current.status_code, 200)
        self.assertEqual(
            [b["id"] for b in current.data["results"]],
            [upcoming.id, upcoming_confirmed.id],
        )

        history = self.client.get("/api/bookings/my/?scope=history")
        self.assertEqual(history.status_code, 200)
        history_ids = {b["id"] for b in history.data["results"]}
        self.assertEqual(history_ids, {past.id, past_created.id, cancelled.id})
        self.assertNotIn(other.id, history_ids)

    def test_my_default_scope_is_current(self):
        upcoming = self._booking(self.client_a, self.mechanic_1, self._future())
        self._booking(
            self.client_a,
            self.mechanic_1,
            self._future(-1),
            status=Booking.Status.COMPLETED,
        )
        self.client.force_authenticate(self.client_a)
        response = self.client.get("/api/bookings/my/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([b["id"] for b in response.data["results"]], [upcoming.id])

    def test_my_invalid_scope_returns_400(self):
        self.client.force_authenticate(self.client_a)
        response = self.client.get("/api/bookings/my/?scope=nope")
        self.assertEqual(response.status_code, 400)

    def test_my_is_paginated(self):
        for i in range(12):
            self._booking(self.client_a, self.mechanic_1, self._future(i + 1))
        self.client.force_authenticate(self.client_a)
        response = self.client.get("/api/bookings/my/?scope=current")
        self.assertEqual(response.data["count"], 12)
        self.assertEqual(len(response.data["results"]), 10)
        page2 = self.client.get("/api/bookings/my/?scope=current&page=2")
        self.assertEqual(len(page2.data["results"]), 2)

    def test_my_is_client_only(self):
        self.client.force_authenticate(self.mech_user_1)
        self.assertEqual(self.client.get("/api/bookings/my/").status_code, 403)

    def test_my_requires_auth(self):
        self.assertEqual(self.client.get("/api/bookings/my/").status_code, 401)

    # --- GET /api/staff/bookings/ ------------------------------------

    def _at(self, day, hour):
        tz = timezone.get_current_timezone()
        return timezone.make_aware(datetime.combine(day, time(hour, 0)), tz)

    def test_client_on_staff_bookings_returns_403(self):
        self.client.force_authenticate(self.client_a)
        response = self.client.get("/api/staff/bookings/?date=2030-01-01")
        self.assertEqual(response.status_code, 403)

    def test_staff_requires_auth(self):
        response = self.client.get("/api/staff/bookings/?date=2030-01-01")
        self.assertEqual(response.status_code, 401)

    def test_mechanic_sees_only_own_bookings_for_the_day(self):
        day = timezone.localdate() + timedelta(days=3)
        own_morning = self._booking(
            self.client_a, self.mechanic_1, self._at(day, 9)
        )
        own_afternoon = self._booking(
            self.client_b, self.mechanic_1, self._at(day, 14)
        )
        self._booking(self.client_a, self.mechanic_2, self._at(day, 10))
        self._booking(
            self.client_a,
            self.mechanic_1,
            self._at(day + timedelta(days=1), 9),
        )

        self.client.force_authenticate(self.mech_user_1)
        response = self.client.get(f"/api/staff/bookings/?date={day.isoformat()}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [b["id"] for b in response.data],
            [own_morning.id, own_afternoon.id],
        )

    def test_staff_requires_valid_date(self):
        self.client.force_authenticate(self.mech_user_1)
        self.assertEqual(self.client.get("/api/staff/bookings/").status_code, 400)
        self.assertEqual(
            self.client.get("/api/staff/bookings/?date=garbage").status_code, 400
        )
        self.assertEqual(
            self.client.get("/api/staff/bookings/?date=2030-02-31").status_code, 400
        )
