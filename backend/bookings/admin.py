from django.contrib import admin

from .models import Booking, BookingEvent


class BookingEventInline(admin.TabularInline):
    model = BookingEvent
    extra = 0
    can_delete = False
    readonly_fields = ("actor", "from_status", "to_status", "note", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "client",
        "mechanic",
        "service",
        "start_at",
        "end_at",
        "status",
        "price",
    )
    list_filter = ("status", "mechanic")
    search_fields = ("client__username", "mechanic__name", "service__name")
    date_hierarchy = "start_at"
    inlines = [BookingEventInline]


@admin.register(BookingEvent)
class BookingEventAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "actor", "from_status", "to_status", "created_at")
    list_filter = ("to_status",)
