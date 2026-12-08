from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from bookings.models import Booking, BookingEvent
from catalog.models import Mechanic, Service


class AdminApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username="admin1", password="pw", role=User.Role.ADMIN
        )
        cls.client_user = User.objects.create_user(
            username="client1", password="pw", role=User.Role.CLIENT
        )
        cls.mechanic_user = User.objects.create_user(
            username="mech1", password="pw", role=User.Role.MECHANIC
        )
        cls.service = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )
        cls.mechanic = Mechanic.objects.create(
            name="Ivan", specialization="Engines"
        )
        start = timezone.now() + timedelta(days=1)
        cls.booking = Booking.objects.create(
            client=cls.client_user,
            mechanic=cls.mechanic,
            service=cls.service,
            start_at=start,
            end_at=start + timedelta(hours=1),
            price=Decimal("50.00"),
        )
        cls.event = BookingEvent.objects.create(
            booking=cls.booking,
            actor=cls.client_user,
            from_status=None,
            to_status=Booking.Status.CREATED,
        )

    def _endpoints(self):
        m = f"/api/admin/mechanics/{self.mechanic.pk}/"
        s = f"/api/admin/services/{self.service.pk}/"
        u = f"/api/admin/users/{self.client_user.pk}/"
        return [
            ("get", "/api/admin/mechanics/"),
            ("post", "/api/admin/mechanics/"),
            ("get", m),
            ("patch", m),
            ("delete", m),
            ("get", "/api/admin/services/"),
            ("post", "/api/admin/services/"),
            ("get", s),
            ("patch", s),
            ("delete", s),
            ("get", "/api/admin/users/"),
            ("patch", u),
            ("patch", u + "role/"),
            ("patch", u + "block/"),
            ("get", "/api/admin/events/"),
            ("get", "/api/admin/audit-log/"),
        ]

    # --- access control ---------------------------------------------------

    def test_client_and_mechanic_get_403_on_every_admin_endpoint(self):
        for user in (self.client_user, self.mechanic_user):
            self.client.force_authenticate(user=user)
            for method, url in self._endpoints():
                with self.subTest(user=user.username, method=method, url=url):
                    response = getattr(self.client, method)(url, {}, format="json")
                    self.assertEqual(
                        response.status_code, status.HTTP_403_FORBIDDEN
                    )
        self.assertTrue(Mechanic.objects.filter(pk=self.mechanic.pk).exists())
        self.assertTrue(Service.objects.filter(pk=self.service.pk).exists())

    def test_anonymous_gets_401_on_every_admin_endpoint(self):
        for method, url in self._endpoints():
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, {}, format="json")
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # --- mechanics --------------------------------------------------------

    def test_admin_creates_mechanic_with_services_and_image_url(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            "/api/admin/mechanics/",
            {
                "name": "Petr",
                "specialization": "Brakes",
                "bio": "Ten years of experience",
                "image_url": "https://example.com/petr.png",
                "service_ids": [self.service.pk],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["image_url"], "https://example.com/petr.png")
        self.assertEqual(
            [item["id"] for item in response.data["services"]], [self.service.pk]
        )
        mechanic = Mechanic.objects.get(pk=response.data["id"])
        self.assertEqual(list(mechanic.services.all()), [self.service])

    def test_admin_updates_mechanic_services(self):
        other = Service.objects.create(
            name="Brakes", duration_min=90, price=Decimal("120.00")
        )
        self.mechanic.services.set([self.service])
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/mechanics/{self.mechanic.pk}/",
            {"service_ids": [other.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(list(self.mechanic.services.all()), [other])

    def test_mechanic_cannot_be_linked_to_non_mechanic_user(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            "/api/admin/mechanics/",
            {
                "name": "Petr",
                "specialization": "Brakes",
                "user": self.client_user.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_list_includes_inactive_mechanics(self):
        hidden = Mechanic.objects.create(
            name="Hidden", specialization="None", is_active=False
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.get("/api/admin/mechanics/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertIn(hidden.pk, ids)

    def test_delete_mechanic_with_bookings_returns_409(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(f"/api/admin/mechanics/{self.mechanic.pk}/")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Mechanic.objects.filter(pk=self.mechanic.pk).exists())

    def test_delete_mechanic_without_bookings_returns_204(self):
        free = Mechanic.objects.create(name="Free", specialization="None")
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(f"/api/admin/mechanics/{free.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Mechanic.objects.filter(pk=free.pk).exists())

    # --- services ---------------------------------------------------------

    def test_admin_creates_service(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            "/api/admin/services/",
            {"name": "Diagnostics", "duration_min": 45, "price": "30.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Service.objects.filter(name="Diagnostics").exists())

    def test_service_with_invalid_price_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            "/api/admin/services/",
            {"name": "Free", "duration_min": 45, "price": "0.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_list_includes_inactive_services(self):
        hidden = Service.objects.create(
            name="Retired",
            duration_min=30,
            price=Decimal("10.00"),
            is_active=False,
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.get("/api/admin/services/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertIn(hidden.pk, ids)

    def test_admin_deactivates_service(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/services/{self.service.pk}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.service.refresh_from_db()
        self.assertFalse(self.service.is_active)

    def test_delete_service_with_bookings_returns_409(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(f"/api/admin/services/{self.service.pk}/")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Service.objects.filter(pk=self.service.pk).exists())

    def test_delete_service_without_bookings_returns_204(self):
        free = Service.objects.create(
            name="Unused", duration_min=15, price=Decimal("5.00")
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(f"/api/admin/services/{free.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Service.objects.filter(pk=free.pk).exists())

    # --- users ------------------------------------------------------------

    def test_admin_changes_user_role(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.client_user.pk}/",
            {"role": User.Role.MECHANIC},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], User.Role.MECHANIC)
        self.client_user.refresh_from_db()
        self.assertEqual(self.client_user.role, User.Role.MECHANIC)

    def test_role_alias_endpoint_changes_role(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.client_user.pk}/role/",
            {"role": User.Role.MECHANIC},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client_user.refresh_from_db()
        self.assertEqual(self.client_user.role, User.Role.MECHANIC)

    def test_invalid_role_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.client_user.pk}/",
            {"role": "superuser"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.client_user.refresh_from_db()
        self.assertEqual(self.client_user.role, User.Role.CLIENT)

    def test_empty_patch_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.client_user.pk}/", {}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_role_alias_ignores_is_active(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.client_user.pk}/role/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.is_active)

    def test_admin_blocks_another_user(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            f"/api/admin/users/{self.client_user.pk}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client_user.refresh_from_db()
        self.assertFalse(self.client_user.is_active)

    def test_block_alias_endpoint_blocks_and_unblocks(self):
        self.client.force_authenticate(user=self.admin)
        url = f"/api/admin/users/{self.client_user.pk}/block/"
        response = self.client.patch(url, {"is_active": False}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client_user.refresh_from_db()
        self.assertFalse(self.client_user.is_active)

        response = self.client.patch(url, {"is_active": True}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.is_active)

    def test_admin_cannot_block_self(self):
        self.client.force_authenticate(user=self.admin)
        for suffix in ("", "block/"):
            with self.subTest(suffix=suffix):
                response = self.client.patch(
                    f"/api/admin/users/{self.admin.pk}/{suffix}",
                    {"is_active": False},
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_users_list_search(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get("/api/admin/users/", {"search": "mech1"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        usernames = [item["username"] for item in response.data["results"]]
        self.assertEqual(usernames, ["mech1"])

    def test_users_list_is_paginated(self):
        for index in range(12):
            User.objects.create_user(username=f"extra{index}", password="pw")
        self.client.force_authenticate(user=self.admin)

        first = self.client.get("/api/admin/users/")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["count"], 15)
        self.assertEqual(len(first.data["results"]), 10)

        second = self.client.get("/api/admin/users/", {"page": 2})
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(len(second.data["results"]), 5)

    def test_users_list_does_not_expose_password(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get("/api/admin/users/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data["results"]:
            self.assertNotIn("password", item)

    # --- events (action journal) -----------------------------------------

    def test_events_list_contains_who_which_booking_and_transition(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get("/api/admin/events/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        row = response.data["results"][0]
        self.assertEqual(row["booking"], self.booking.pk)
        self.assertEqual(row["actor"]["username"], "client1")
        self.assertIsNone(row["from_status"])
        self.assertEqual(row["to_status"], Booking.Status.CREATED)
        self.assertEqual(row["mechanic"], "Ivan")
        self.assertEqual(row["service"], "Oil Change")
        self.assertIn("created_at", row)

    def test_events_are_paginated_newest_first(self):
        for _ in range(12):
            BookingEvent.objects.create(
                booking=self.booking,
                actor=self.mechanic_user,
                from_status=Booking.Status.CREATED,
                to_status=Booking.Status.CONFIRMED,
            )
        self.client.force_authenticate(user=self.admin)

        first = self.client.get("/api/admin/events/", {"page": 1})
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["count"], 13)
        self.assertEqual(len(first.data["results"]), 10)
        self.assertEqual(first.data["results"][0]["actor"]["username"], "mech1")

        second = self.client.get("/api/admin/events/", {"page": 2})
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(len(second.data["results"]), 3)

    def test_audit_log_alias_returns_same_data(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get("/api/admin/audit-log/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
