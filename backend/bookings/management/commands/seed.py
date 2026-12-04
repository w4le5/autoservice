"""Populate the database with demo data. Safe to run repeatedly."""
import os
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from bookings.models import Booking, BookingEvent
from catalog.models import Mechanic, MechanicService, Service

User = get_user_model()

RANDOM_SEED = 42

# Working day window for generated bookings (minutes from midnight).
DAY_START_MIN = 9 * 60
DAY_END_MIN = 18 * 60
SLOT_STEP_MIN = 30

SERVICES = [
    ("Express diagnostics", 30, "15.00"),
    ("Oil change", 45, "40.00"),
    ("Tire fitting", 60, "35.00"),
    ("Brake pads replacement", 90, "80.00"),
    ("Air conditioning service", 120, "95.00"),
    ("Suspension repair", 150, "160.00"),
    ("Engine diagnostics", 180, "120.00"),
    ("Timing belt replacement", 240, "300.00"),
]

MECHANIC_NAMES = [
    "Alexey Petrov",
    "Dmitry Ivanov",
    "Sergey Smirnov",
    "Andrey Kuznetsov",
    "Nikolay Popov",
    "Ivan Sokolov",
    "Maxim Lebedev",
    "Pavel Kozlov",
    "Artem Novikov",
    "Roman Morozov",
    "Vladimir Volkov",
    "Yuri Solovyov",
    "Denis Vasiliev",
    "Oleg Zaytsev",
    "Timur Pavlov",
    "Aidar Nurlanov",
    "Erlan Bekov",
    "Marat Sadykov",
    "Ruslan Karimov",
    "Kirill Orlov",
]

SPECIALIZATIONS = [
    "Engine repair",
    "Brakes and suspension",
    "Electrical systems",
    "Transmission",
    "Diagnostics",
    "Tires and wheels",
    "Air conditioning",
    "General maintenance",
]

BIO_TEMPLATE = (
    "{name} has {years} years of experience in {spec_lower}. "
    "Careful, punctual and always explains the work before starting."
)

EXTRA_CLIENTS = [
    ("client2", "Anna", "Sidorova"),
    ("client3", "Elena", "Fedorova"),
    ("client4", "Igor", "Romanov"),
]

# (time kind, final status). Covers all four statuses across past/today/future.
BOOKING_PLAN = (
    [("past", Booking.Status.COMPLETED)] * 10
    + [("past", Booking.Status.CANCELLED)] * 4
    + [("today", Booking.Status.CONFIRMED)] * 2
    + [("today", Booking.Status.CREATED)] * 2
    + [("future", Booking.Status.CREATED)] * 10
    + [("future", Booking.Status.CONFIRMED)] * 6
    + [("future", Booking.Status.CANCELLED)] * 3
)


class Command(BaseCommand):
    help = "Clear demo data and create users, services, mechanics and bookings."

    def handle(self, *args, **options):
        password = os.environ.get("SEED_PASSWORD")
        if not password:
            raise CommandError(
                "Environment variable SEED_PASSWORD is required. Set it in .env."
            )

        rng = random.Random(RANDOM_SEED)

        with transaction.atomic():
            self._clear()
            admin, mechanic_user, clients = self._create_users(password)
            services = self._create_services()
            mechanic_services = self._create_mechanics(rng, services, mechanic_user)
            bookings_count = self._create_bookings(
                rng, admin, clients, mechanic_services
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {len(clients) + 2} users, {len(services)} services, "
                f"{len(mechanic_services)} mechanics, {bookings_count} bookings."
            )
        )

    def _clear(self):
        # Order matters: bookings protect users, mechanics and services.
        BookingEvent.objects.all().delete()
        Booking.objects.all().delete()
        MechanicService.objects.all().delete()
        Mechanic.objects.all().delete()
        Service.objects.all().delete()

    def _upsert_user(self, username, password, **fields):
        user, _ = User.objects.update_or_create(
            username=username,
            defaults={"email": f"{username}@example.com", "is_active": True, **fields},
        )
        user.set_password(password)
        user.save(update_fields=["password"])
        return user

    def _create_users(self, password):
        admin = self._upsert_user(
            "admin",
            password,
            first_name="Admin",
            last_name="User",
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        mechanic_user = self._upsert_user(
            "mechanic",
            password,
            first_name="Alexey",
            last_name="Petrov",
            role=User.Role.MECHANIC,
            is_staff=False,
            is_superuser=False,
        )
        clients = [
            self._upsert_user(
                "client",
                password,
                first_name="Client",
                last_name="User",
                role=User.Role.CLIENT,
                is_staff=False,
                is_superuser=False,
            )
        ]
        for username, first_name, last_name in EXTRA_CLIENTS:
            clients.append(
                self._upsert_user(
                    username,
                    password,
                    first_name=first_name,
                    last_name=last_name,
                    role=User.Role.CLIENT,
                    is_staff=False,
                    is_superuser=False,
                )
            )
        return admin, mechanic_user, clients

    def _create_services(self):
        return [
            Service.objects.create(
                name=name,
                duration_min=duration,
                price=Decimal(price),
                is_active=True,
            )
            for name, duration, price in SERVICES
        ]

    def _create_mechanics(self, rng, services, mechanic_user):
        """Return {mechanic: [services offered]}."""
        result = {}
        for index, name in enumerate(MECHANIC_NAMES, start=1):
            specialization = SPECIALIZATIONS[(index - 1) % len(SPECIALIZATIONS)]
            mechanic = Mechanic.objects.create(
                user=mechanic_user if index == 1 else None,
                name=name,
                specialization=specialization,
                bio=BIO_TEMPLATE.format(
                    name=name,
                    years=rng.randint(2, 20),
                    spec_lower=specialization.lower(),
                ),
                image_url=f"https://picsum.photos/seed/{index}/400/300",
                is_active=True,
            )
            offered = rng.sample(services, rng.randint(2, 5))
            MechanicService.objects.bulk_create(
                [MechanicService(mechanic=mechanic, service=s) for s in offered]
            )
            result[mechanic] = offered
        return result

    def _create_bookings(self, rng, admin, clients, mechanic_services):
        mechanics = list(mechanic_services)
        busy = {mechanic.pk: [] for mechanic in mechanics}
        today = timezone.localdate()
        events = []

        for kind, status in BOOKING_PLAN:
            mechanic, service, start_at, end_at = self._pick_slot(
                rng, kind, today, mechanics, mechanic_services, busy
            )
            client = rng.choice(clients)
            booking = Booking.objects.create(
                client=client,
                mechanic=mechanic,
                service=service,
                start_at=start_at,
                end_at=end_at,
                status=status,
                price=service.price,
            )
            staff_actor = mechanic.user or admin
            for from_status, to_status, actor_kind in self._history(rng, status):
                events.append(
                    BookingEvent(
                        booking=booking,
                        actor=client if actor_kind == "client" else staff_actor,
                        from_status=from_status,
                        to_status=to_status,
                        note="Seed data",
                    )
                )

        BookingEvent.objects.bulk_create(events)
        return len(BOOKING_PLAN)

    def _pick_slot(self, rng, kind, today, mechanics, mechanic_services, busy):
        """Find a free slot (no overlap for the chosen mechanic)."""
        for _ in range(1000):
            mechanic = rng.choice(mechanics)
            service = rng.choice(mechanic_services[mechanic])

            if kind == "past":
                day = today - timedelta(days=rng.randint(1, 30))
            elif kind == "today":
                day = today
            else:
                day = today + timedelta(days=rng.randint(1, 14))

            latest_start = DAY_END_MIN - service.duration_min
            minutes = rng.randrange(DAY_START_MIN, latest_start + 1, SLOT_STEP_MIN)
            start_at = timezone.make_aware(
                datetime.combine(day, time(minutes // 60, minutes % 60))
            )
            end_at = start_at + timedelta(minutes=service.duration_min)

            if any(start_at < b_end and end_at > b_start for b_start, b_end in busy[mechanic.pk]):
                continue

            busy[mechanic.pk].append((start_at, end_at))
            return mechanic, service, start_at, end_at

        raise CommandError("Could not find a free slot for a seed booking.")

    def _history(self, rng, status):
        """Valid status path as (from, to, actor_kind) tuples."""
        S = Booking.Status
        path = [("", S.CREATED, "client")]
        if status == S.CONFIRMED:
            path.append((S.CREATED, S.CONFIRMED, "staff"))
        elif status == S.COMPLETED:
            path.append((S.CREATED, S.CONFIRMED, "staff"))
            path.append((S.CONFIRMED, S.COMPLETED, "staff"))
        elif status == S.CANCELLED:
            if rng.random() < 0.5:
                path.append((S.CREATED, S.CANCELLED, "client"))
            else:
                path.append((S.CREATED, S.CONFIRMED, "staff"))
                path.append((S.CONFIRMED, S.CANCELLED, "staff"))
        return path
