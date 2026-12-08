"""Routes mounted under /api/admin/ (admin role only)."""
from django.urls import path
from rest_framework.routers import SimpleRouter

from accounts.admin_views import AdminUserViewSet
from bookings.admin_views import AdminEventListView
from catalog.admin_views import AdminMechanicViewSet, AdminServiceViewSet

router = SimpleRouter()
router.register("mechanics", AdminMechanicViewSet, basename="admin-mechanic")
router.register("services", AdminServiceViewSet, basename="admin-service")
router.register("users", AdminUserViewSet, basename="admin-user")

urlpatterns = [
    path("events/", AdminEventListView.as_view(), name="admin-events"),
    # Alias from docs/SPEC.md.
    path("audit-log/", AdminEventListView.as_view(), name="admin-audit-log"),
    *router.urls,
]
