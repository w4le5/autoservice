from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Service(models.Model):
    name = models.CharField(max_length=255)
    duration_min = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "services"

    def __str__(self):
        return self.name


class Mechanic(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="mechanic_profile",
    )
    name = models.CharField(max_length=255)
    specialization = models.CharField(max_length=255)
    bio = models.TextField(null=True, blank=True)
    image_url = models.CharField(max_length=500, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    services = models.ManyToManyField(
        Service,
        through="MechanicService",
        related_name="mechanics",
    )

    class Meta:
        db_table = "mechanics"

    def __str__(self):
        return self.name


class MechanicService(models.Model):
    mechanic = models.ForeignKey(
        Mechanic,
        on_delete=models.CASCADE,
        related_name="mechanic_services",
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="mechanic_services",
    )

    class Meta:
        db_table = "mechanic_services"
        constraints = [
            models.UniqueConstraint(
                fields=["mechanic", "service"],
                name="uniq_mechanic_service",
            ),
        ]

    def __str__(self):
        return f"{self.mechanic_id} - {self.service_id}"
