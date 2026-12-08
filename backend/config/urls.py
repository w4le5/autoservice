"""Root URL configuration."""
from django.contrib import admin
from django.urls import include, path

from bookings.views import (
    BookingCancelView,
    BookingStatusView,
    StaffBookingListView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/admin/", include("config.admin_urls")),
    path(
        "api/bookings/<int:pk>/status/",
        BookingStatusView.as_view(),
        name="booking-status",
    ),
    path(
        "api/bookings/<int:pk>/cancel/",
        BookingCancelView.as_view(),
        name="booking-cancel",
    ),
    path(
        "api/staff/bookings/",
        StaffBookingListView.as_view(),
        name="staff-bookings",
    ),
    path("api/bookings/", include("bookings.urls")),
    path("api/", include("catalog.urls")),
]
