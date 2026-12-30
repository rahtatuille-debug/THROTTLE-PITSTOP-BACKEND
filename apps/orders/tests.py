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


class HelmetOrderTests(TestCase):
    """Helmets are ordered by colourway + size, checked against the helmet's own data."""

    def setUp(self):
        cache.clear()
        self.helmet = Product.objects.get(slug="axor-catalogue-axor-kylo-bean-helmet")
        self.colour = self.helmet.helmet["colourways"][0]
        self.size = self.colour["sizes"][0]

    def order(self, **item):
        line = {"product_id": self.helmet.pk, "quantity": 1, **item}
        return APIClient().post("/api/orders/", {
            "customer_name": "Otieno", "customer_phone": "0712345678", "delivery_address": "Karen",
            "payment_method": "cod", "items": [line],
        }, format="json")

    def test_priced_helmet_is_orderable(self):
        self.assertFalse(self.helmet.catalogue_only)
        self.assertTrue(self.helmet.in_stock)
        self.assertIsNone(self.helmet.stock)

    def test_order_records_colour_and_size(self):
        response = self.order(colour=self.colour["name"], size=self.size, quantity=2)
        self.assertEqual(response.status_code, 201)
        item = Order.objects.get().items.get()
        self.assertEqual((item.colour, item.size, item.quantity), (self.colour["name"], self.size, 2))
        self.assertEqual(item.unit_price, Decimal("28000"))
        detail = APIClient().get(f"/api/orders/{response.data['id']}/").data
        self.assertEqual(detail["items"][0]["colour"], self.colour["name"])
        self.assertEqual(detail["items"][0]["size"], self.size)
        self.helmet.refresh_from_db()
        self.assertIsNone(self.helmet.stock)  # untracked stock is left alone

    def test_colour_and_size_are_required_and_checked(self):
        self.assertEqual(self.order().status_code, 400)
        self.assertEqual(self.order(colour=self.colour["name"]).status_code, 400)
        self.assertEqual(self.order(colour="NOT A COLOUR", size=self.size).status_code, 400)
        self.assertEqual(self.order(colour=self.colour["name"], size="XXXXL").status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_unpriced_or_hidden_helmets_cannot_be_ordered(self):
        hidden = Product.objects.get(slug="axor-catalogue-axor-mx-carbon-helmet")
        colour = hidden.helmet["colourways"][0]
        response = APIClient().post("/api/orders/", {
            "customer_name": "Otieno", "customer_phone": "0712345678", "delivery_address": "Karen",
            "payment_method": "cod",
            "items": [{"product_id": hidden.pk, "quantity": 1, "colour": colour["name"], "size": colour["sizes"][0]}],
        }, format="json")
        self.assertEqual(response.status_code, 400)


class WhatsAppOrderTests(TestCase):
    def test_orders_default_to_whatsapp(self):
        cache.clear()
        category = Category.objects.create(name="Gear", slug="gear-test")
        product = Product.objects.create(name="Gloves", slug="gloves-test", category=category,
                                         price=Decimal("3000"), stock=4, is_active=True)
        response = APIClient().post("/api/orders/", {
            "customer_name": "Achieng", "customer_phone": "0712345678", "delivery_address": "Karen",
            "items": [{"product_id": product.pk, "quantity": 1}],
        }, format="json")
        self.assertEqual(response.status_code, 201)
        order = Order.objects.get()
        self.assertEqual(order.payment_method, "whatsapp")
        self.assertEqual(APIClient().get(f"/api/orders/{order.pk}/").data["payment_label"], "Arranged on WhatsApp")
