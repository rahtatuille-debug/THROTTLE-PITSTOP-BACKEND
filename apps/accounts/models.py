from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction


class User(AbstractUser):
    """
    Custom user model. We start from Django's default fields (username,
    email, password, is_staff, etc.) and add what a shop customer needs.

    Customers sign in with their email address. Their username is set to the
    same address (lowercased), which keeps Django admin and staff logins
    working unchanged and makes one customer account per email a database
    rule (usernames are unique).
    """
    phone_number = models.CharField(
        max_length=20,
        blank=True,
        help_text="e.g. 2547XXXXXXXX - used for M-Pesa STK push and order updates",
    )

    def __str__(self):
        return self.email or self.username

    @property
    def display_name(self):
        return self.get_full_name() or self.email or self.username


# Caps on saved addresses and bikes, so one account can't fill the database.
MAX_PER_CUSTOMER = 10


class Address(models.Model):
    """A saved delivery address. The default one fills in checkout."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=40, default="Home", help_text="e.g. Home, Work.")
    recipient_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    address = models.TextField(help_text="Street, building, house number and area.")
    directions = models.CharField(max_length=300, blank=True, help_text="Landmarks or gate instructions for the rider.")
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_default", "-updated_at"]
        verbose_name_plural = "addresses"

    def __str__(self):
        return f"{self.label}: {self.address[:40]}"

    def save(self, *args, **kwargs):
        # Exactly one default per customer: the first address becomes the
        # default, and making one the default clears the others.
        with transaction.atomic():
            others = Address.objects.select_for_update().filter(user=self.user).exclude(pk=self.pk)
            if not others.filter(is_default=True).exists():
                self.is_default = True
            elif self.is_default:
                others.filter(is_default=True).update(is_default=False)
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            was_default = self.is_default
            user = self.user
            result = super().delete(*args, **kwargs)
            if was_default:
                successor = Address.objects.filter(user=user).order_by("-updated_at").first()
                if successor:
                    successor.is_default = True
                    successor.save(update_fields=["is_default"])
            return result


class Bike(models.Model):
    """A bike in the customer's garage. Picked on workshop bookings and orders."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bikes")
    make = models.CharField(max_length=40, help_text="e.g. BMW, Honda, Kawasaki.")
    model = models.CharField(max_length=60, help_text="e.g. F 800 GS, CBR1000RR.")
    year = models.PositiveSmallIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1950), MaxValueValidator(2100)],
    )
    nickname = models.CharField(max_length=40, blank=True)
    registration = models.CharField("number plate", max_length=12, blank=True)
    notes = models.CharField(max_length=300, blank=True, help_text="Modifications, known issues, tyre sizes.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.label

    @property
    def label(self):
        name = f"{self.make} {self.model}".strip()
        if self.year:
            name = f"{name} ({self.year})"
        return f"{self.nickname}: {name}" if self.nickname else name


class WishlistItem(models.Model):
    """Gear saved for later."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="wishlisted")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_wishlist_item"),
        ]

    def __str__(self):
        return f"{self.user} saved {self.product}"
