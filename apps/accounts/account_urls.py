from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.workshop.views import BookingViewSet

from .views import AddressViewSet, BikeViewSet, WishlistItemView, WishlistView

router = SimpleRouter()
router.register("addresses", AddressViewSet, basename="account-address")
router.register("bikes", BikeViewSet, basename="account-bike")
router.register("bookings", BookingViewSet, basename="account-booking")

# Mounted at /api/account/ - everything here needs a signed-in customer and
# only ever returns their own records.
urlpatterns = [
    path("wishlist/", WishlistView.as_view(), name="account-wishlist"),
    path("wishlist/<int:product_id>/", WishlistItemView.as_view(), name="account-wishlist-item"),
    path("", include(router.urls)),
]
