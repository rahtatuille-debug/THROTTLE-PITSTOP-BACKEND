from django.contrib import admin

from .emails import notify_customer_of_status
from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id", "contact_name", "service", "preferred_date", "preferred_time",
        "bike_description", "status", "confirmed_for",
    )
    list_display_links = ("id", "contact_name")
    list_editable = ("status",)
    list_filter = ("status", "service", "preferred_date")
    search_fields = ("contact_name", "contact_phone", "user__email", "bike_description", "details")
    date_hierarchy = "preferred_date"
    ordering = ("preferred_date", "preferred_time")
    autocomplete_fields = ("product",)
    readonly_fields = (
        "user", "contact_name", "contact_phone", "service", "bike_description",
        "preferred_date", "preferred_time", "details", "created_at", "updated_at",
    )
    fieldsets = (
        ("What the customer asked for", {
            "fields": ("service", "product", "bike_description", "preferred_date", "preferred_time", "details"),
        }),
        ("Customer", {"fields": ("contact_name", "contact_phone", "user")}),
        ("Workshop", {
            "description": "Confirming the booking, or marking the bike ready to collect, emails the customer.",
            "fields": ("status", "confirmed_for", "shop_message", "staff_notes"),
        }),
        ("Record", {"fields": ("created_at", "updated_at")}),
    )

    def has_add_permission(self, request):
        # Bookings come from customers' accounts. Phone bookings go in the
        # staff calendar as before.
        return False

    def save_model(self, request, obj, form, change):
        previous = Booking.objects.filter(pk=obj.pk).values_list("status", flat=True).first() if change else None
        super().save_model(request, obj, form, change)
        if obj.status != previous:
            notify_customer_of_status(obj)


# Show how many bookings are waiting on the admin home page card.
_admin_index = admin.site.index


def _index_with_booking_count(request, extra_context=None):
    context = {
        "waiting_bookings": Booking.objects.filter(status=Booking.STATUS_REQUESTED).count(),
        **(extra_context or {}),
    }
    return _admin_index(request, extra_context=context)


admin.site.index = _index_with_booking_count
