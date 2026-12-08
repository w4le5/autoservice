from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from catalog.models import Mechanic, MechanicService, Service

from .models import Booking, BookingEvent

User = get_user_model()
URL = "/api/bookings/"


class BookingCreateTests(APITestCase):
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
        cls.service = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )
        cls.other_service = Service.objects.create(
            name="Brake Repair", duration_min=90, price=Decimal("120.00")
        )
        cls.mechanic = Mechanic.objects.create(
            name="Ivan", specialization="Engines"
        )
        MechanicService.objects.create(mechanic=cls.mechanic, service=cls.service)
        cls.base = (timezone.now() + timedelta(days=3)).replace(
            hour=10, minute=0, second=0, microsecond=0
        )

    def setUp(self):
        self.client.force_authenticate(self.client_user)

    def _at(self, hours=0, minutes=0):
        return self.base + timedelta(hours=hours, minutes=minutes)

    def _payload(self, start, **extra):
        data = {
            "mechanic": self.mechanic.pk,
            "service": self.service.pk,
            "start_at": start.isoformat(),
            "comment": "please be quick",
        }
        data.update(extra)
        return data

    def _existing(self, start, end, status=Booking.Status.CREATED):
        return Booking.objects.create(
            client=self.other_client,
            mechanic=self.mechanic,
            service=self.service,
            start_at=start,
            end_at=end,
            status=status,
            price=self.service.price,
        )

    def test_create_success_sets_end_at_price_and_event(self):
        start = self._at()
        response = self.client.post(URL, self._payload(start), format="json")

        self.assertEqual(response.status_code, 201, response.data)
        booking = Booking.objects.get(pk=response.data["id"])
        self.assertEqual(booking.client, self.client_user)
        self.assertEqual(booking.status, Booking.Status.CREATED)
        self.assertEqual(booking.end_at, start + timedelta(minutes=60))
        self.assertEqual(booking.price, Decimal("50.00"))
        self.assertEqual(booking.comment, "please be quick")

        event = BookingEvent.objects.get(booking=booking)
        self.assertIsNone(event.from_status)
        self.assertEqual(event.to_status, Booking.Status.CREATED)
        self.assertEqual(event.actor, self.client_user)

    def test_overlap_returns_409(self):
        self._existing(self._at(), self._at(hours=1))

        response = self.client.post(
            URL, self._payload(self._at(minutes=30)), format="json"
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "slot_taken")
        self.assertEqual(response.data["detail"], "Это время у механика уже занято")
        self.assertEqual(Booking.objects.count(), 1)

    def test_back_to_back_after_existing_is_allowed(self):
        self._existing(self._at(), self._at(hours=1))

        response = self.client.post(
            URL, self._payload(self._at(hours=1)), format="json"
        )

        self.assertEqual(response.status_code, 201, response.data)

    def test_back_to_back_before_existing_is_allowed(self):
        self._existing(self._at(), self._at(hours=1))

        response = self.client.post(
            URL, self._payload(self._at(hours=-1)), format="json"
        )

        self.assertEqual(response.status_code, 201, response.data)

    def test_cancelled_booking_does_not_block(self):
        self._existing(
            self._at(), self._at(hours=1), status=Booking.Status.CANCELLED
        )

        response = self.client.post(URL, self._payload(self._at()), format="json")

        self.assertEqual(response.status_code, 201, response.data)

    def test_confirmed_booking_blocks(self):
        self._existing(
            self._at(), self._at(hours=1), status=Booking.Status.CONFIRMED
        )

        response = self.client.post(URL, self._payload(self._at()), format="json")

        self.assertEqual(response.status_code, 409)

    def test_body_client_end_at_and_price_are_ignored(self):
        start = self._at()
        payload = self._payload(
            start,
            client=self.other_client.pk,
            client_id=self.other_client.pk,
            end_at=(start + timedelta(hours=5)).isoformat(),
            price="1.00",
        )

        response = self.client.post(URL, payload, format="json")

        self.assertEqual(response.status_code, 201, response.data)
        booking = Booking.objects.get(pk=response.data["id"])
        self.assertEqual(booking.client, self.client_user)
        self.assertEqual(booking.end_at, start + timedelta(minutes=60))
        self.assertEqual(booking.price, Decimal("50.00"))

    def test_mechanic_does_not_offer_service_returns_400(self):
        payload = self._payload(self._at(), service=self.other_service.pk)

        response = self.client.post(URL, payload, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Booking.objects.exists())

    def test_inactive_mechanic_returns_400(self):
        inactive = Mechanic.objects.create(
            name="Off", specialization="None", is_active=False
        )
        MechanicService.objects.create(mechanic=inactive, service=self.service)

        response = self.client.post(
            URL, self._payload(self._at(), mechanic=inactive.pk), format="json"
        )

        self.assertEqual(response.status_code, 400)

    def test_start_in_the_past_returns_400(self):
        past = timezone.now() - timedelta(hours=1)

        response = self.client.post(URL, self._payload(past), format="json")

        self.assertEqual(response.status_code, 400)

    def test_without_token_returns_401(self):
        self.client.force_authenticate(None)

        response = self.client.post(URL, self._payload(self._at()), format="json")

        self.assertEqual(response.status_code, 401)

    def test_non_client_role_returns_403(self):
        self.client.force_authenticate(self.mechanic_user)

        response = self.client.post(URL, self._payload(self._at()), format="json")

        self.assertEqual(response.status_code, 403)
