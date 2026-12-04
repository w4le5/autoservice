from django.urls import path

from .views import (
    MechanicBusyView,
    MechanicDetailView,
    MechanicListView,
    ServiceListView,
)

urlpatterns = [
    path("services/", ServiceListView.as_view(), name="service-list"),
    path("mechanics/", MechanicListView.as_view(), name="mechanic-list"),
    path("mechanics/<int:pk>/", MechanicDetailView.as_view(), name="mechanic-detail"),
    path(
        "mechanics/<int:pk>/busy/",
        MechanicBusyView.as_view(),
        name="mechanic-busy",
    ),
]
