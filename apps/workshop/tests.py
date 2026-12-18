from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Bike, User

from .models import Booking

PASSWORD = "Pitstop-Karen-2026"


def next_weekday(weekday, after=1):
    day = timezone.localdate() + timedelta(days=after)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day


@override_settings(SHOP_NOTIFICATION_EMAIL="workshop@example.com")
class BookingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="a@example.com", email="a@example.com", password=PASSWORD,
            first_name="Wanjiru", last_name="Kamau", phone_number="0712345678",
        )
        self.bike = Bike.objects.create(user=self.user, make="BMW", model="F 800 GS", year=2012)
        self.client = APIClient()
        tokens = self.client.post("/api/auth/login/", {"email": "a@example.com", "password": PASSWORD}, format="json").data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    def book(self, **extra):
        data = {"service": "service", "preferred_date": next_weekday(1).isoformat(),
                "preferred_time": "morning", "bike": self.bike.pk, "details": "Due a service", **extra}
        return self.client.post("/api/account/bookings/", data, format="json")

    def test_book_fills_contact_details_and_tells_the_shop(self):
        response = self.book()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["contact_name"], "Wanjiru Kamau")
        self.assertEqual(response.data["contact_phone"], "0712345678")
        self.assertEqual(response.data["bike_description"], "BMW F 800 GS (2012)")
        self.assertEqual(response.data["status_label"], "Requested")
        self.assertTrue(response.data["can_cancel"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["workshop@example.com"])
        self.assertIn("BMW F 800 GS", mail.outbox[0].body)

    def test_date_rules(self):
        sunday = self.book(preferred_date=next_weekday(6).isoformat())
        self.assertEqual(sunday.status_code, 400)
        self.assertIn("Sundays", str(sunday.data))
        past = self.book(preferred_date=(timezone.localdate() - timedelta(days=1)).isoformat())
        self.assertEqual(past.status_code, 400)
        too_far = self.book(preferred_date=next_weekday(2, after=70).isoformat())
        self.assertEqual(too_far.status_code, 400)

    def test_fitting_can_name_the_product_by_slug(self):
        from decimal import Decimal

        from apps.catalog.models import Category, Product

        category = Category.objects.create(name="Lights", slug="lights-test")
        Product.objects.create(name="Test light", slug="test-light", category=category,
                               price=Decimal("12000"), stock=None, is_active=True)
        response = self.book(service="fitting", product="test-light")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["product_name"], "Test light")

    def test_limits_ownership_and_cancelling(self):
        for _ in range(3):
            self.assertEqual(self.book().status_code, 201)
        self.assertEqual(self.book().status_code, 400)  # three open bookings at most
        booking = Booking.objects.first()
        cancelled = self.client.post(f"/api/account/bookings/{booking.pk}/cancel/")
        self.assertEqual(cancelled.data["status"], "cancelled")
        booking = Booking.objects.exclude(status="cancelled").first()
        booking.status = Booking.STATUS_IN_PROGRESS
        booking.save()
        self.assertEqual(self.client.post(f"/api/account/bookings/{booking.pk}/cancel/").status_code, 400)

        other = User.objects.create_user(username="b@example.com", email="b@example.com", password=PASSWORD)
        other_client = APIClient()
        tokens = other_client.post("/api/auth/login/", {"email": "b@example.com", "password": PASSWORD}, format="json").data
        other_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(other_client.get("/api/account/bookings/").data, [])
        self.assertEqual(other_client.post(f"/api/account/bookings/{booking.pk}/cancel/").status_code, 404)
        # Someone else's bike can't be booked in.
        self.assertEqual(
            other_client.post("/api/account/bookings/", {
                "service": "service", "preferred_date": next_weekday(1).isoformat(),
                "preferred_time": "morning", "bike": self.bike.pk, "contact_phone": "0712000000",
            }, format="json").status_code,
            400,
        )

    def test_guests_cannot_book_and_options_are_public(self):
        self.assertEqual(APIClient().post("/api/account/bookings/", {}, format="json").status_code, 401)
        options = APIClient().get("/api/bookings/options/").data
        self.assertIn({"value": "fitting", "label": "Fitting lights or accessories"}, options["services"])

    def test_staff_confirming_in_admin_emails_the_customer(self):
        booking_id = self.book().data["id"]
        mail.outbox.clear()
        staff = User.objects.create_superuser(username="boss", email="boss@example.com", password=PASSWORD)
        self.client.force_login(staff)
        home = self.client.get("/admin/")
        self.assertContains(home, "1 waiting")
        page = self.client.get(f"/admin/workshop/booking/{booking_id}/change/")
        self.assertEqual(page.status_code, 200)
        response = self.client.post(f"/admin/workshop/booking/{booking_id}/change/", {
            "product": "", "status": "confirmed",
            "confirmed_for_0": next_weekday(1).isoformat(), "confirmed_for_1": "10:00:00",
            "shop_message": "Bring the service book.", "staff_notes": "",
        })
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["adminform"].errors)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["a@example.com"])
        self.assertIn("confirmed", mail.outbox[0].subject)
        self.assertIn("Bring the service book.", mail.outbox[0].body)
        self.client.logout()
        listed = APIClient()
        tokens = listed.post("/api/auth/login/", {"email": "a@example.com", "password": PASSWORD}, format="json").data
        listed.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        row = listed.get("/api/account/bookings/").data[0]
        self.assertEqual(row["status_label"], "Confirmed")
        self.assertEqual(row["shop_message"], "Bring the service book.")
        self.assertNotIn("staff_notes", row)
