import threading
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone

from catalog.models import Mechanic, MechanicService, Service

from .models import Booking, BookingEvent
from .services import SlotTakenError, create_booking

User = get_user_model()

THREADS = 10
JOIN_TIMEOUT = 60


class ConcurrentBookingTests(TransactionTestCase):
    """Real concurrency: threads commit in separate DB connections,
    so this must be a TransactionTestCase (not wrapped in one transaction)."""

    def setUp(self):
        self.clients = [
            User.objects.create_user(
                username=f"race_client_{i}", password="pw", role=User.Role.CLIENT
            )
            for i in range(THREADS)
        ]
        self.service = Service.objects.create(
            name="Oil Change", duration_min=60, price=Decimal("50.00")
        )
        self.mechanic = Mechanic.objects.create(
            name="Ivan", specialization="Engines"
        )
        MechanicService.objects.create(
            mechanic=self.mechanic, service=self.service
        )
        self.start_at = (timezone.now() + timedelta(days=3)).replace(
            hour=10, minute=0, second=0, microsecond=0
        )

    def _worker(self, client, barrier, results):
        try:
            barrier.wait(timeout=10)
            booking = create_booking(
                client=client,
                mechanic=self.mechanic,
                service=self.service,
                start_at=self.start_at,
            )
            results.append(("created", booking.pk))
        except SlotTakenError:
            results.append(("conflict", None))
        except Exception as exc:  # noqa: BLE001 - reported by the assertions
            results.append(("error", repr(exc)))
        finally:
            # Each thread has its own DB connection: close it explicitly.
            connections.close_all()

    def test_ten_simultaneous_bookings_create_exactly_one(self):
        barrier = threading.Barrier(THREADS)
        results = []
        threads = [
            threading.Thread(
                target=self._worker, args=(client, barrier, results)
            )
            for client in self.clients
        ]

        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=JOIN_TIMEOUT)

        self.assertFalse(
            any(thread.is_alive() for thread in threads),
            "Some threads did not finish in time",
        )
        self.assertEqual(len(results), THREADS, results)

        outcomes = [kind for kind, _ in results]
        errors = [value for kind, value in results if kind == "error"]
        self.assertEqual(errors, [], "Unexpected errors in threads")
        self.assertEqual(outcomes.count("created"), 1, results)
        self.assertEqual(outcomes.count("conflict"), THREADS - 1, results)

        self.assertEqual(
            Booking.objects.filter(mechanic=self.mechanic).count(), 1
        )
        self.assertEqual(BookingEvent.objects.count(), 1)
