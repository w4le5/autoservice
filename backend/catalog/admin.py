from django.contrib import admin

from .models import Mechanic, MechanicService, Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "duration_min", "price", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)


class MechanicServiceInline(admin.TabularInline):
    model = MechanicService
    extra = 1


@admin.register(Mechanic)
class MechanicAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "specialization", "user", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "specialization")
    inlines = [MechanicServiceInline]
