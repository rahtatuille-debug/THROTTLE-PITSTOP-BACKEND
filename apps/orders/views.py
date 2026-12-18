from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from .models import Order
from .serializers import OrderCreateSerializer, OrderDetailSerializer, OrderSummarySerializer


class OrderCreateView(generics.CreateAPIView):
    """POST /api/orders/ - guest checkout, no auth required (design decision 2.4)."""
    queryset = Order.objects.all()
    serializer_class = OrderCreateSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save(
            user=request.user if request.user.is_authenticated else None
        )
        detail = OrderDetailSerializer(order)
        headers = self.get_success_headers(detail.data)
        return Response(detail.data, status=status.HTTP_201_CREATED, headers=headers)


class OrderDetailView(generics.RetrieveAPIView):
    """
    GET /api/orders/<id>/ - used by the order-confirmation/tracking page.

    Guest orders are deliberately public-by-id (no auth), since there's no
    logged-in user to check ownership against - see handoff Section 3.2.4.
    An order id isn't realistically enumerable at this shop's scale. There
    is intentionally no list endpoint at this permission level (see urls.py).

    Orders placed from an account are only shown to that account (and
    staff): there is someone to check, so we do.
    """
    serializer_class = OrderDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = "pk"

    def get_queryset(self):
        orders = Order.objects.select_related("bike").prefetch_related("items")
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return orders
        if user.is_authenticated:
            return orders.filter(Q(user__isnull=True) | Q(user=user))
        return orders.filter(user__isnull=True)


class MyOrderListView(generics.ListAPIView):
    """GET /api/account/orders/ - the signed-in customer's orders, newest first."""
    serializer_class = OrderSummarySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related("items")
            .order_by("-created_at")
        )


class MyOrderDetailView(generics.RetrieveAPIView):
    """GET /api/account/orders/<id>/ - one of the customer's own orders."""
    serializer_class = OrderDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).select_related("bike").prefetch_related("items")
