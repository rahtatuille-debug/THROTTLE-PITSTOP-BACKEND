from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product

from .models import Order, OrderItem

PASSWORD = "Pitstop-Karen-2026"


class OrdersMovedToWhatsAppTests(TestCase):
    """Customers order on WhatsApp, so the API takes and shows no orders.
    Orders placed before the switch stay in Django admin."""

    def setUp(self):
        cache.clear()
        category = Category.objects.create(name="Lights", slug="lights-test")
        self.product = Product.objects.create(name="Test light", slug="test-light", category=category,
                                              price=Decimal("12000"), stock=10, is_active=True)
        self.user = User.objects.create_user(username="a@example.com", email="a@example.com", password=PASSWORD)
        self.order = Order.objects.create(customer_name="Wanjiru", customer_phone="0712345678",
                                          delivery_address="Karen", payment_method="cod", user=self.user)
        OrderItem.objects.create(order=self.order, product=self.product, product_name="Test light",
                                 unit_price=Decimal("12000"), quantity=1)

    def test_no_public_order_endpoints(self):
        client = APIClient()
        response = client.post("/api/orders/", {
            "customer_name": "Guest", "customer_phone": "0712345678", "delivery_address": "Karen",
            "payment_method": "cod", "items": [{"product_id": self.product.pk, "quantity": 1}],
        }, format="json")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(client.get(f"/api/orders/{self.order.pk}/").status_code, 404)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(Order.objects.count(), 1)

    def test_no_account_order_endpoints(self):
        client = APIClient()
        tokens = client.post("/api/auth/login/", {"email": self.user.email, "password": PASSWORD}, format="json").data
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(client.get("/api/account/orders/").status_code, 404)
        self.assertEqual(client.get(f"/api/account/orders/{self.order.pk}/").status_code, 404)

    def test_past_orders_stay_in_admin(self):
        User.objects.create_superuser(username="staff", email="staff@example.com", password=PASSWORD)
        self.client.login(username="staff", password=PASSWORD)
        self.assertContains(self.client.get("/admin/orders/order/"), "Wanjiru")
        self.assertContains(self.client.get(f"/admin/orders/order/{self.order.pk}/change/"), "Test light")
