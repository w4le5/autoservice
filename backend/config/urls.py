"""Root URL configuration."""
from django.contrib import admin
from django.urls import include, path

from bookings.views import BookingCancelView, BookingStatusView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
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
    path("api/bookings/", include("bookings.urls")),
    path("api/", include("catalog.urls")),
]
