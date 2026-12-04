from datetime import datetime
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from bookings.models import Booking

from .models import Mechanic, MechanicService, Service


def aware(*args):
    return timezone.make_aware(datetime(*args))


class CatalogTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.oil = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )
        cls.brakes = Service.objects.create(
            name="Brake Repair", duration_min=90, price=Decimal("120.00")
        )
        cls.hidden = Service.objects.create(
            name="Retired", duration_min=30, price=Decimal("10.00"), is_active=False
        )

        cls.ivan = Mechanic.objects.create(
            name="Ivan Petrov", specialization="Engine", image_url="http://x/i.png"
        )
        cls.olga = Mechanic.objects.create(
            name="Olga Smirnova", specialization="Brakes"
        )
        cls.inactive = Mechanic.objects.create(
            name="Ghost Mechanic", specialization="Engine", is_active=False
        )
        MechanicService.objects.create(mechanic=cls.ivan, service=cls.oil)
        MechanicService.objects.create(mechanic=cls.ivan, service=cls.hidden)
        MechanicService.objects.create(mechanic=cls.olga, service=cls.brakes)
        MechanicService.objects.create(mechanic=cls.inactive, service=cls.oil)

        cls.client_user = User.objects.create_user(
            username="client1", email="c1@example.com", password="pass12345!"
        )

    # --- services -------------------------------------------------------

    def test_services_returns_only_active(self):
        response = self.client.get(reverse("service-list"))
        self.assertEqual(response.status_code, 200)
        names = {item["name"] for item in response.data}
        self.assertEqual(names, {"Oil Change", "Brake Repair"})

    # --- mechanics list -------------------------------------------------

    def test_mechanics_list_only_active(self):
        response = self.client.get(reverse("mechanic-list"))
        self.assertEqual(response.status_code, 200)
        names = {item["name"] for item in response.data["results"]}
        self.assertEqual(names, {"Ivan Petrov", "Olga Smirnova"})

    def test_search_by_name(self):
        response = self.client.get(reverse("mechanic-list"), {"search": "ivan"})
        names = [item["name"] for item in response.data["results"]]
        self.assertEqual(names, ["Ivan Petrov"])

    def test_search_by_specialization(self):
        response = self.client.get(reverse("mechanic-list"), {"search": "brakes"})
        names = [item["name"] for item in response.data["results"]]
        self.assertEqual(names, ["Olga Smirnova"])

    def test_filter_by_service(self):
        response = self.client.get(
            reverse("mechanic-list"), {"service": self.brakes.id}
        )
        names = [item["name"] for item in response.data["results"]]
        self.assertEqual(names, ["Olga Smirnova"])

    def test_filter_by_invalid_service_returns_400(self):
        response = self.client.get(reverse("mechanic-list"), {"service": "abc"})
        self.assertEqual(response.status_code, 400)

    def test_pagination_is_ten_per_page(self):
        for i in range(15):
            Mechanic.objects.create(name=f"Bulk {i:02d}", specialization="General")
        # 2 active from setUpTestData + 15 bulk = 17 active mechanics.
        first = self.client.get(reverse("mechanic-list"))
        self.assertEqual(first.data["count"], 17)
        self.assertEqual(len(first.data["results"]), 10)
        self.assertIsNotNone(first.data["next"])

        second = self.client.get(reverse("mechanic-list"), {"page": 2})
        self.assertEqual(len(second.data["results"]), 7)

    # --- mechanic detail ------------------------------------------------

    def test_detail_contains_active_services_and_image_url(self):
        response = self.client.get(reverse("mechanic-detail", args=[self.ivan.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["image_url"], "http://x/i.png")
        service_names = [s["name"] for s in response.data["services"]]
        self.assertEqual(service_names, ["Oil Change"])

    def test_detail_of_inactive_mechanic_returns_404(self):
        response = self.client.get(reverse("mechanic-detail", args=[self.inactive.id]))
        self.assertEqual(response.status_code, 404)

    # --- busy -----------------------------------------------------------

    def _booking(self, status, start, end):
        return Booking.objects.create(
            client=self.client_user,
            mechanic=self.ivan,
            service=self.oil,
            start_at=start,
            end_at=end,
            status=status,
            price=self.oil.price,
        )

    def test_busy_requires_auth(self):
        response = self.client.get(
            reverse("mechanic-busy", args=[self.ivan.id]), {"date": "2030-01-15"}
        )
        self.assertEqual(response.status_code, 401)

    def test_busy_excludes_cancelled_bookings(self):
        self._booking(
            Booking.Status.CREATED, aware(2030, 1, 15, 9), aware(2030, 1, 15, 10)
        )
        self._booking(
            Booking.Status.CONFIRMED, aware(2030, 1, 15, 11), aware(2030, 1, 15, 12)
        )
        self._booking(
            Booking.Status.CANCELLED, aware(2030, 1, 15, 13), aware(2030, 1, 15, 14)
        )
        self._booking(
            Booking.Status.CREATED, aware(2030, 1, 16, 9), aware(2030, 1, 16, 10)
        )

        self.client.force_authenticate(self.client_user)
        response = self.client.get(
            reverse("mechanic-busy", args=[self.ivan.id]), {"date": "2030-01-15"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)
        for slot in response.data:
            self.assertEqual(set(slot.keys()), {"start_at", "end_at"})

    def test_busy_requires_valid_date(self):
        self.client.force_authenticate(self.client_user)
        url = reverse("mechanic-busy", args=[self.ivan.id])
        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"date": "15-01-2030"}).status_code, 400)

    def test_busy_unknown_mechanic_returns_404(self):
        self.client.force_authenticate(self.client_user)
        response = self.client.get(
            reverse("mechanic-busy", args=[999999]), {"date": "2030-01-15"}
        )
        self.assertEqual(response.status_code, 404)
