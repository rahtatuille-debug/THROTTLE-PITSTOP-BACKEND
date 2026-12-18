from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Address, Bike, User, WishlistItem


class AddressInline(admin.StackedInline):
    model = Address
    extra = 0
    fields = ("label", "recipient_name", "phone", "address", "directions", "is_default")


class BikeInline(admin.TabularInline):
    model = Bike
    extra = 0
    fields = ("make", "model", "year", "nickname", "registration", "notes")


class WishlistInline(admin.TabularInline):
    model = WishlistItem
    extra = 0
    fields = ("product", "created_at")
    readonly_fields = ("product", "created_at")
    can_delete = False
    verbose_name_plural = "saved gear"

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Customers and staff. To reset a customer's password by hand, open
    them and use the "this form" link under Password."""

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Shop details", {"fields": ("phone_number",)}),
    )
    list_display = ("email", "first_name", "last_name", "phone_number", "is_staff", "date_joined")
    list_filter = ("is_staff", "is_active", "date_joined")
    search_fields = ("username", "email", "first_name", "last_name", "phone_number")
    ordering = ("-date_joined",)
    inlines = [AddressInline, BikeInline, WishlistInline]
