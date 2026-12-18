import re
from decimal import Decimal

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product

from .models import Address, Bike, User, WishlistItem

PASSWORD = "Pitstop-Karen-2026"


class AccountTestCase(TestCase):
    def setUp(self):
        cache.clear()  # rate limits and lockouts are kept in the cache
        self.client = APIClient()

    def register(self, email="Rider@Example.com", **extra):
        data = {"email": email, "password": PASSWORD, "first_name": "Wanjiru", "last_name": "Kamau", **extra}
        return self.client.post("/api/auth/register/", data, format="json")

    def sign_in(self, client, user):
        response = client.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return response


class SignUpAndSignInTests(AccountTestCase):
    def test_register_signs_in_and_normalises_email(self):
        response = self.register(phone_number="0712 345 678")
        self.assertEqual(response.status_code, 201)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "rider@example.com")
        self.assertEqual(response.data["user"]["phone_number"], "0712345678")
        user = User.objects.get()
        self.assertEqual(user.username, "rider@example.com")
        self.assertNotIn("password", response.data["user"])

    def test_one_account_per_email_whatever_the_case(self):
        self.register()
        response = self.register(email="RIDER@example.com")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_weak_password_is_refused(self):
        response = self.client.post(
            "/api/auth/register/",
            {"email": "a@example.com", "password": "12345678", "first_name": "A"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)

    def test_login_is_case_insensitive_and_errors_do_not_reveal_accounts(self):
        self.register()
        ok = self.client.post("/api/auth/login/", {"email": "RIDER@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["user"]["first_name"], "Wanjiru")
        wrong_password = self.client.post("/api/auth/login/", {"email": "rider@example.com", "password": "nope"}, format="json")
        no_account = self.client.post("/api/auth/login/", {"email": "nobody@example.com", "password": "nope"}, format="json")
        self.assertEqual(wrong_password.status_code, 400)
        self.assertEqual(wrong_password.data, no_account.data)

    def test_repeated_wrong_passwords_lock_the_email_for_a_while(self):
        self.register()
        for _ in range(8):
            self.client.post("/api/auth/login/", {"email": "rider@example.com", "password": "nope"}, format="json")
        response = self.client.post("/api/auth/login/", {"email": "rider@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 429)

    def test_refresh_gives_a_new_access_token_and_logout_revokes(self):
        tokens = self.register().data
        refreshed = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.assertIn("access", refreshed.data)
        # Parallel refreshes with the same token both work (no rotation race).
        again = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(again.status_code, 200)
        self.client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}, format="json")
        after_logout = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(after_logout.status_code, 401)

    def test_staff_can_still_sign_in_by_username(self):
        User.objects.create_user(username="manager", email="manager@example.com", password=PASSWORD, is_staff=True)
        response = self.client.post("/api/auth/login/", {"email": "manager@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200)


class ProfileTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.user = User.objects.get()
        self.sign_in(self.client, self.user)

    def test_me_needs_sign_in(self):
        self.assertEqual(APIClient().get("/api/auth/me/").status_code, 401)

    def test_update_name_and_phone(self):
        response = self.client.patch("/api/auth/me/", {"first_name": "Wanji", "phone_number": "+254 712 000 111"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["phone_number"], "+254712000111")
        bad = self.client.patch("/api/auth/me/", {"phone_number": "12"}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_changing_email_needs_the_password_and_keeps_username_in_step(self):
        refused = self.client.patch("/api/auth/me/", {"email": "new@example.com"}, format="json")
        self.assertEqual(refused.status_code, 400)
        ok = self.client.patch("/api/auth/me/", {"email": "New@Example.com", "current_password": PASSWORD}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")
        self.assertEqual(self.user.username, "new@example.com")

    def test_change_password_signs_other_devices_out(self):
        other_device = APIClient()
        other_refresh = other_device.post(
            "/api/auth/login/", {"email": self.user.email, "password": PASSWORD}, format="json"
        ).data["refresh"]
        response = self.client.post(
            "/api/auth/password/", {"current_password": PASSWORD, "new_password": "Brand-New-Visor-9"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertEqual(
            other_device.post("/api/auth/refresh/", {"refresh": other_refresh}, format="json").status_code, 401
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Brand-New-Visor-9"))

    def test_delete_account_removes_personal_details(self):
        Address.objects.create(user=self.user, recipient_name="W", phone="0712345678", address="Karen")
        Bike.objects.create(user=self.user, make="BMW", model="F 800 GS")
        refused = self.client.post("/api/auth/delete/", {"password": "wrong"}, format="json")
        self.assertEqual(refused.status_code, 400)
        response = self.client.post("/api/auth/delete/", {"password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 204)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertEqual(self.user.email, "")
        self.assertFalse(Address.objects.exists())
        self.assertFalse(Bike.objects.exists())
        login = APIClient().post("/api/auth/login/", {"email": "rider@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 400)


class PasswordResetTests(AccountTestCase):
    def test_reset_by_email(self):
        self.register()
        response = self.client.post("/api/auth/password-reset/", {"email": "RIDER@example.com"}, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r"http\S+reset-password\?uid=(\S+)&token=(\S+)", mail.outbox[0].body)
        self.assertIsNotNone(link)
        uid, token = link.groups()
        done = self.client.post(
            "/api/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "Fresh-Gloves-2027"},
            format="json",
        )
        self.assertEqual(done.status_code, 200)
        self.assertIn("access", done.data)
        # The link only works once.
        again = self.client.post(
            "/api/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "Another-One-2027"},
            format="json",
        )
        self.assertEqual(again.status_code, 400)
        login = self.client.post("/api/auth/login/", {"email": "rider@example.com", "password": "Fresh-Gloves-2027"}, format="json")
        self.assertEqual(login.status_code, 200)

    def test_unknown_email_gets_the_same_answer_and_no_email(self):
        response = self.client.post("/api/auth/password-reset/", {"email": "nobody@example.com"}, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(mail.outbox), 0)


class SavedDetailsTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.user = User.objects.get()
        self.sign_in(self.client, self.user)
        self.register(email="other@example.com")
        self.other = User.objects.get(email="other@example.com")
        self.client_other = APIClient()
        self.sign_in(self.client_other, self.other)

    def add_address(self, client=None, **extra):
        data = {"label": "Home", "recipient_name": "Wanjiru", "phone": "0712345678", "address": "Karen Road", **extra}
        return (client or self.client).post("/api/account/addresses/", data, format="json")

    def test_first_address_is_default_and_only_one_default(self):
        first = self.add_address().data
        self.assertTrue(first["is_default"])
        second = self.add_address(label="Work", is_default=True).data
        addresses = {a["id"]: a for a in self.client.get("/api/account/addresses/").data}
        self.assertFalse(addresses[first["id"]]["is_default"])
        self.assertTrue(addresses[second["id"]]["is_default"])
        # Deleting the default hands it to another address.
        self.client.delete(f"/api/account/addresses/{second['id']}/")
        self.assertTrue(Address.objects.get(pk=first["id"]).is_default)

    def test_customers_only_see_their_own_addresses_and_bikes(self):
        mine = self.add_address().data
        bike = self.client.post("/api/account/bikes/", {"make": "BMW", "model": "F 800 GS", "year": 2012}, format="json").data
        self.assertEqual(bike["label"], "BMW F 800 GS (2012)")
        self.assertEqual(self.client_other.get("/api/account/addresses/").data, [])
        self.assertEqual(self.client_other.get(f"/api/account/addresses/{mine['id']}/").status_code, 404)
        self.assertEqual(self.client_other.delete(f"/api/account/bikes/{bike['id']}/").status_code, 404)
        self.assertTrue(Bike.objects.filter(pk=bike["id"]).exists())

    def test_limits_and_validation(self):
        for i in range(10):
            self.add_address(label=f"Place {i}")
        self.assertEqual(self.add_address(label="One too many").status_code, 400)
        future = self.client.post("/api/account/bikes/", {"make": "KTM", "model": "390", "year": 2099}, format="json")
        self.assertEqual(future.status_code, 400)
        plate = self.client.post("/api/account/bikes/", {"make": "KTM", "model": "390", "registration": " kmfa 123b "}, format="json")
        self.assertEqual(plate.data["registration"], "KMFA 123B")

    def test_wishlist(self):
        category = Category.objects.create(name="Gloves", slug="gloves-test")
        product = Product.objects.create(name="Test gloves", slug="test-gloves", category=category,
                                         price=Decimal("4500"), stock=3, is_active=True)
        first = self.client.post("/api/account/wishlist/", {"product_id": product.pk}, format="json")
        again = self.client.post("/api/account/wishlist/", {"product_id": product.pk}, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(again.status_code, 200)
        listed = self.client.get("/api/account/wishlist/").data
        self.assertEqual([item["product"]["slug"] for item in listed], ["test-gloves"])
        self.assertEqual(self.client_other.get("/api/account/wishlist/").data, [])
        # Hidden products drop off the list.
        product.is_active = False
        product.save()
        self.assertEqual(self.client.get("/api/account/wishlist/").data, [])
        self.client.delete(f"/api/account/wishlist/{product.pk}/")
        self.assertFalse(WishlistItem.objects.exists())
