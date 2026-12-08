import csv
import io
from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from bookings.models import Booking
from catalog.models import Mechanic, Service

User = get_user_model()

JSON_URL = "/api/admin/reports/load/"
CSV_URL = "/api/admin/reports/load.csv"
PERIOD = {"from": "2030-01-10", "to": "2030-01-20"}


def aware(year, month, day, hour=12):
    return datetime(year, month, day, hour, tzinfo=dt_timezone.utc)


class MechanicLoadReportTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username="admin1", password="pw", role=User.Role.ADMIN
        )
        cls.client_user = User.objects.create_user(
            username="client1", password="pw", role=User.Role.CLIENT
        )
        cls.busy = Mechanic.objects.create(name="Busy", specialization="Engines")
        cls.idle = Mechanic.objects.create(name="Idle", specialization="Brakes")
        cls.service = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )

        # Inside the period: 2 created/confirmed + 1 cancelled.
        cls._booking(cls.busy, aware(2030, 1, 12), Booking.Status.CREATED)
        cls._booking(cls.busy, aware(2030, 1, 14), Booking.Status.CONFIRMED)
        cls._booking(cls.busy, aware(2030, 1, 16), Booking.Status.CANCELLED)
        # Outside the period: must be ignored.
        cls._booking(cls.busy, aware(2030, 1, 5), Booking.Status.CANCELLED)
        cls._booking(cls.busy, aware(2030, 1, 25), Booking.Status.COMPLETED)

    @classmethod
    def _booking(cls, mechanic, start, status):
        return Booking.objects.create(
            client=cls.client_user,
            mechanic=mechanic,
            service=cls.service,
            start_at=start,
            end_at=start + timedelta(hours=1),
            status=status,
            price=cls.service.price,
        )

    def _rows(self, params=None):
        self.client.force_authenticate(self.admin)
        response = self.client.get(JSON_URL, params or PERIOD)
        self.assertEqual(response.status_code, 200)
        return {row["mechanic_id"]: row for row in response.data["results"]}

    def test_mechanic_without_bookings_is_present_with_zeros(self):
        rows = self._rows()
        self.assertIn(self.idle.id, rows)
        self.assertEqual(rows[self.idle.id]["total_bookings"], 0)
        self.assertEqual(rows[self.idle.id]["cancelled_bookings"], 0)

    def test_cancellations_are_counted(self):
        rows = self._rows()
        self.assertEqual(rows[self.busy.id]["total_bookings"], 3)
        self.assertEqual(rows[self.busy.id]["cancelled_bookings"], 1)

    def test_bookings_outside_period_are_ignored(self):
        rows = self._rows({"from": "2030-03-01", "to": "2030-03-10"})
        self.assertEqual(rows[self.busy.id]["total_bookings"], 0)
        self.assertEqual(rows[self.busy.id]["cancelled_bookings"], 0)

    def test_invalid_dates_return_400(self):
        self.client.force_authenticate(self.admin)
        cases = [
            {},
            {"from": "2030-01-10"},
            {"from": "not-a-date", "to": "2030-01-20"},
            {"from": "2030-01-10", "to": "2030-13-45"},
            {"from": "2030-01-20", "to": "2030-01-10"},
        ]
        for params in cases:
            with self.subTest(params=params):
                self.assertEqual(self.client.get(JSON_URL, params).status_code, 400)
                self.assertEqual(self.client.get(CSV_URL, params).status_code, 400)

    def test_csv_content_type_and_body(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(CSV_URL, PERIOD)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        self.assertIn("attachment", response["Content-Disposition"])

        parsed = list(csv.reader(io.StringIO(response.content.decode("utf-8"))))
        self.assertEqual(
            parsed[0],
            ["mechanic_id", "mechanic_name", "total_bookings", "cancelled_bookings"],
        )
        by_id = {int(row[0]): row for row in parsed[1:]}
        self.assertEqual(by_id[self.busy.id][2:], ["3", "1"])
        self.assertEqual(by_id[self.idle.id][2:], ["0", "0"])

    def test_client_gets_403(self):
        self.client.force_authenticate(self.client_user)
        self.assertEqual(self.client.get(JSON_URL, PERIOD).status_code, 403)
        self.assertEqual(self.client.get(CSV_URL, PERIOD).status_code, 403)
