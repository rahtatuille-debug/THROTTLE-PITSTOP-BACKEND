from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Bike, User
from apps.catalog.models import Category, Product

from .models import Order

PASSWORD = "Pitstop-Karen-2026"


def signed_in_client(user):
    client = APIClient()
    tokens = client.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


class AccountOrderTests(TestCase):
    def setUp(self):
        cache.clear()
        category = Category.objects.create(name="Lights", slug="lights-test")
        self.product = Product.objects.create(name="Test light", slug="test-light", category=category,
                                              price=Decimal("12000"), stock=10, is_active=True)
        self.user = User.objects.create_user(username="a@example.com", email="a@example.com", password=PASSWORD)
        self.other = User.objects.create_user(username="b@example.com", email="b@example.com", password=PASSWORD)
        self.bike = Bike.objects.create(user=self.user, make="BMW", model="F 800 GS", year=2012)
        self.others_bike = Bike.objects.create(user=self.other, make="Honda", model="CBR1000RR")

    def order_data(self, **extra):
        return {
            "customer_name": "Wanjiru", "customer_phone": "0712345678", "delivery_address": "Karen",
            "payment_method": "cod", "items": [{"product_id": self.product.pk, "quantity": 1}], **extra,
        }

    def test_signed_in_order_is_linked_and_listed(self):
        client = signed_in_client(self.user)
        created = client.post("/api/orders/", self.order_data(bike=self.bike.pk), format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["bike"], "BMW F 800 GS (2012)")
        order = Order.objects.get()
        self.assertEqual(order.user, self.user)
        history = client.get("/api/account/orders/").data
        self.assertEqual(history["count"], 1)
        row = history["results"][0]
        self.assertEqual(row["item_names"], ["Test light"])
        self.assertEqual(row["status_label"], "Pending")
        self.assertEqual(Decimal(row["total"]), Decimal("12000"))
        self.assertEqual(client.get(f"/api/account/orders/{order.pk}/").status_code, 200)
        self.assertEqual(signed_in_client(self.other).get("/api/account/orders/").data["count"], 0)
        self.assertEqual(signed_in_client(self.other).get(f"/api/account/orders/{order.pk}/").status_code, 404)

    def test_cannot_tag_an_order_with_someone_elses_bike(self):
        client = signed_in_client(self.user)
        response = client.post("/api/orders/", self.order_data(bike=self.others_bike.pk), format="json")
        self.assertEqual(response.status_code, 400)
        guest = APIClient().post("/api/orders/", self.order_data(bike=self.bike.pk), format="json")
        self.assertEqual(guest.status_code, 400)

    def test_guest_checkout_still_works_and_stays_public_by_id(self):
        created = APIClient().post("/api/orders/", self.order_data(), format="json")
        self.assertEqual(created.status_code, 201)
        self.assertIsNone(Order.objects.get().user)
        self.assertEqual(APIClient().get(f"/api/orders/{created.data['id']}/").status_code, 200)

    def test_account_orders_are_private_on_the_public_endpoint(self):
        created = signed_in_client(self.user).post("/api/orders/", self.order_data(), format="json")
        url = f"/api/orders/{created.data['id']}/"
        self.assertEqual(APIClient().get(url).status_code, 404)
        self.assertEqual(signed_in_client(self.other).get(url).status_code, 404)
        self.assertEqual(signed_in_client(self.user).get(url).status_code, 200)
