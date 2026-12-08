from django.urls import path

from .views import BookingCreateView, BookingDetailView, MyBookingListView

urlpatterns = [
    path("", BookingCreateView.as_view(), name="booking-create"),
    path("my/", MyBookingListView.as_view(), name="booking-my"),
    path("<int:pk>/", BookingDetailView.as_view(), name="booking-detail"),
]
