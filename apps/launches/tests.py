from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.catalog.models import Product
from .models import Launch, LaunchChapter


class LaunchApiTests(TestCase):
    def setUp(self):
        self.launch = Launch.objects.get(slug="future-eyes-x100")
        self.product = self.launch.product

    def test_seeded_launch_detail(self):
        data = self.client.get("/api/launches/future-eyes-x100/").json()
        self.assertEqual(data["headline"], "X100")
        self.assertEqual([c["kind"] for c in data["chapters"]], ["problem", "detail", "specs", "story"])
        self.assertEqual(data["specs"][0], {"prefix": "", "value": 18000.0, "unit": "lm", "label": "Light output per pair"})
        self.assertTrue(data["hero_image"].startswith("http://testserver/static/"))
        self.assertIsNone(data["hero_video"])
        self.assertEqual(data["photos"], [])

    def test_price_and_stock_come_from_the_product(self):
        self.product.price = 52000
        self.product.stock = 3
        self.product.save()
        product = self.client.get("/api/launches/future-eyes-x100/").json()["product"]
        self.assertEqual(product["price"], "52000.00")
        self.assertTrue(product["in_stock"])
        self.assertEqual(product["slug"], "future-eyes-x100")

    def test_unpublished_or_hidden_launches_are_not_public(self):
        detail = "/api/launches/future-eyes-x100/"
        self.launch.is_published = False
        self.launch.save()
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get("/api/launches/").json(), [])
        self.launch.is_published = True
        self.launch.save()
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        self.assertEqual(self.client.get(detail).status_code, 404)

    def test_list_is_newest_first(self):
        other = Product.objects.get(slug="future-eyes-x80-pro")
        Launch.objects.create(product=other, headline="X80 Pro", is_published=True)
        slugs = [item["slug"] for item in self.client.get("/api/launches/").json()]
        self.assertEqual(slugs, ["future-eyes-x80-pro", "future-eyes-x100"])

    def test_uploaded_file_wins_over_link(self):
        chapter = self.launch.chapters.get(kind="detail")
        chapter.image = "launches/night.jpg"
        chapter.save()
        detail = next(c for c in self.client.get("/api/launches/future-eyes-x100/").json()["chapters"]
                      if c["kind"] == "detail")
        self.assertTrue(detail["image"].endswith("/media/launches/night.jpg"))

    def test_compare_chapter_needs_both_photos(self):
        chapter = LaunchChapter(launch=self.launch, kind=LaunchChapter.COMPARE, image_link="/a.jpg")
        with self.assertRaisesMessage(Exception, "missing: after"):
            chapter.full_clean()
        chapter.image_after_link = "https://example.com/b.jpg"
        chapter.full_clean()


class LaunchAdminTests(TestCase):
    def test_admin_edit_page_shows_live_price(self):
        admin = get_user_model().objects.create_superuser("boss", "boss@example.com", "pw")
        self.client.force_login(admin)
        launch = Launch.objects.get(slug="future-eyes-x100")
        page = self.client.get(reverse("admin:launches_launch_change", args=[launch.pk]))
        self.assertContains(page, "KES 50,000")
        self.assertContains(page, "Before / after slider")
