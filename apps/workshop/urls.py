from django.urls import path

from .views import BookingOptionsView

urlpatterns = [
    path("bookings/options/", BookingOptionsView.as_view(), name="booking-options"),
]
