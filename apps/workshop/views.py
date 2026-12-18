from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import notify_shop_of_booking
from .models import Booking
from .serializers import BookingOptionsSerializer, BookingSerializer


class BookingViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     viewsets.GenericViewSet):
    """/api/account/bookings/ - the customer's workshop bookings.

    GET lists them (newest first), POST books, POST <id>/cancel/ cancels one
    that hasn't started yet. Customers can't edit a booking; they cancel and
    book again, or call the shop.
    """
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Booking.objects.filter(user=self.request.user).select_related("product")

    def get_throttles(self):
        self.throttle_scope = "bookings" if self.action == "create" else None
        return super().get_throttles()

    def perform_create(self, serializer):
        booking = serializer.save(user=self.request.user)
        notify_shop_of_booking(booking)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if booking.status not in Booking.CANCELLABLE_STATUSES:
            return Response(
                {"detail": "This booking can't be cancelled online any more. Call the shop."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        booking.status = Booking.STATUS_CANCELLED
        booking.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(booking).data)


class BookingOptionsView(APIView):
    """GET /api/bookings/options/ - services and time slots for the booking form."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response(BookingOptionsSerializer.payload())
