from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.orders.serializers import OrderCreateSerializer
from rest_framework.exceptions import ValidationError
from .models import Product


class ShopManagerTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(username="manager", is_staff=True)
        self.url = reverse("admin:catalog_product_changelist")
        self.product = Product.objects.get(slug="axor-catalogue-axor-kylo-bean-helmet")
        self.edit = reverse("admin:catalog_product_change", args=[self.product.pk])

    def test_permissions_and_import(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.staff.user_permissions.add(Permission.objects.get(codename="view_product"))
        self.assertEqual(self.client.post(self.edit, {}).status_code, 403)
        self.assertContains(self.client.get("/admin/"), "Manage products")
        page = self.client.get(self.url, {"q": "Kylo Bean", "category__id__exact": "", "is_active__exact": "1"})
        self.assertContains(page, self.product.name)
        self.assertContains(page, self.product.cover)
        self.assertNotContains(page, "Brutale Fighter")
        self.assertEqual(Product.objects.exclude(helmet={}).count(), 69)
        self.assertEqual(sum(len(p.helmet["colourways"]) for p in Product.objects.exclude(helmet={})), 173)
        self.assertIsNone(self.product.stock)
        self.assertEqual(self.product.price, 28000)  # Kylo price set in 0005
        response = self.client.get("/api/products/?page_size=100").json()
        self.assertEqual(sum("axor-catalogue" in p["slug"] for p in response["results"]), 50)  # 69 imported, 19 unstocked lines hidden (0005)
        self.assertTrue(response["managed_catalogue"])

    def test_edit_and_visibility(self):
        self.staff.user_permissions.add(Permission.objects.get(codename="change_product"))
        self.client.force_login(self.staff)
        p = self.product
        self.assertContains(self.client.get(self.edit), "Units in stock")
        data = dict(name=p.name, category=p.category_id, description="Updated", stock=2, price="12000")
        self.assertEqual(self.client.post(self.edit, data).status_code, 302)
        detail = "/api/products/" + p.slug + "/"
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertContains(self.client.get(self.url, {"is_active__exact": "0"}), p.name)
        self.assertEqual(self.client.post(self.edit, dict(data, is_active="on")).status_code, 302)
        item = self.client.get(detail).json()
        self.assertEqual(item["description"], "Updated")
        self.assertEqual(item["price"], "12000.00")
        self.assertFalse(item["catalogue_only"])  # priced helmets can be ordered by colour + size
        self.assertEqual(item["stock"], 2)  # staff can still track helmet stock if they want to
        self.assertEqual(item["helmet"]["colourways"], p.helmet["colourways"])
        with self.assertRaises(ValidationError):
            OrderCreateSerializer().validate_items([dict(product_id=p.pk, quantity=1)])
        other = Product.objects.create(name="Boots", category=p.category, price=100, stock=2)
        self.assertTrue(other.in_stock)
        self.assertTrue(OrderCreateSerializer().validate_items([dict(product_id=other.pk, quantity=1)]))


class ShopProductTests(TestCase):
    def test_shop_products_have_prices_and_photos(self):
        response = self.client.get("/api/products/?page_size=100").json()
        shop = {p["slug"]: p for p in response["results"] if not p["slug"].startswith("axor-catalogue")}
        self.assertEqual(len(shop), 24)
        boots = shop["motowolf-riding-boots"]
        self.assertEqual(boots["price"], "20000.00")
        self.assertEqual(boots["primary_image"], "http://testserver/static/catalog/products/motowolf-riding-boots.webp")
        self.assertTrue(boots["catalogue_only"])
        self.assertIn("yamaha-tenere-700", shop)
        self.assertIsNone(shop["straps"]["primary_image"])
        detail = self.client.get("/api/products/santa-helmet-mask/").json()
        self.assertEqual(detail["images"][0]["image"], "http://testserver/static/catalog/products/santa-helmet-mask.webp")
        self.assertEqual(Product.objects.get(slug="axor-catalogue-x-cross-dual-visor-orbit-helmet").price, 25000)
        kit = shop["future-eyes-bmw-canbus-kit-x100-z4"]
        self.assertEqual(kit["price"], "62800.00")
        self.assertEqual(shop["future-eyes-bmw-canbus-kit-x100"]["price"], "55000.00")
        self.assertEqual(shop["future-eyes-bmw-canbus-module"]["price"], "13500.00")
        self.assertEqual(kit["category"]["slug"], "lighting")
        self.assertEqual(kit["primary_image"], "http://testserver/static/catalog/products/future-eyes-bmw-canbus-kit-x100-z4.webp")
        self.assertEqual(shop["future-eyes-c4"]["price"], "35000.00")
