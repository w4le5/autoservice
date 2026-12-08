"""Root URL configuration."""
from django.contrib import admin
from django.urls import include, path

from bookings.reports import MechanicLoadReportCsvView, MechanicLoadReportView
from bookings.views import (
    BookingCancelView,
    BookingStatusView,
    StaffBookingListView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path(
        "api/admin/reports/load/",
        MechanicLoadReportView.as_view(),
        name="report-load",
    ),
    path(
        "api/admin/reports/load.csv",
        MechanicLoadReportCsvView.as_view(),
        name="report-load-csv",
    ),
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
