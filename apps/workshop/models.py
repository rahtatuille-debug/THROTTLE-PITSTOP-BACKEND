from django.conf import settings
from django.db import models


class Booking(models.Model):
    """A workshop booking made from a customer account.

    The customer picks a service, a preferred day and part of the day; staff
    confirm a time in admin, move it through the workshop, and the customer
    sees the status in their account.
    """

    SERVICES = [
        ("service", "Routine service"),
        ("brakes", "Brakes"),
        ("chain", "Chain & sprockets"),
        ("tyres", "Tyres & wheels"),
        ("electrical", "Electrical"),
        ("diagnosis", "Diagnosis & repairs"),
        ("fitting", "Fitting lights or accessories"),
        ("other", "Something else"),
    ]
    TIMES = [
        ("morning", "Morning, 9am to 12pm"),
        ("midday", "Midday, 12pm to 3pm"),
        ("afternoon", "Afternoon, 3pm to 6pm"),
    ]

    STATUS_REQUESTED = "requested"
    STATUS_CONFIRMED = "confirmed"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_READY = "ready"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"
    STATUSES = [
        (STATUS_REQUESTED, "Requested"),
        (STATUS_CONFIRMED, "Confirmed"),
        (STATUS_IN_PROGRESS, "In the workshop"),
        (STATUS_READY, "Ready to collect"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]
    OPEN_STATUSES = [STATUS_REQUESTED, STATUS_CONFIRMED, STATUS_IN_PROGRESS, STATUS_READY]
    CANCELLABLE_STATUSES = [STATUS_REQUESTED, STATUS_CONFIRMED]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="bookings",
    )
    service = models.CharField(max_length=20, choices=SERVICES)
    bike = models.ForeignKey(
        "accounts.Bike", null=True, blank=True, on_delete=models.SET_NULL, related_name="bookings",
    )
    # A copy of the bike as it was when booked, so staff still see it if the
    # customer later edits or removes the bike from their garage.
    bike_description = models.CharField("bike", max_length=150, blank=True)
    product = models.ForeignKey(
        "catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="bookings",
        help_text="For fittings: what to fit.",
    )
    preferred_date = models.DateField()
    preferred_time = models.CharField(max_length=12, choices=TIMES)
    details = models.TextField(blank=True, help_text="What the customer says the bike needs.")
    contact_name = models.CharField(max_length=150)
    contact_phone = models.CharField(max_length=20)

    status = models.CharField(max_length=12, choices=STATUSES, default=STATUS_REQUESTED)
    confirmed_for = models.DateTimeField(
        null=True, blank=True, help_text="The agreed drop-off time. The customer sees this.",
    )
    shop_message = models.TextField(
        "message to the customer", blank=True,
        help_text="Shown in the customer's account, e.g. a quote or what to bring.",
    )
    staff_notes = models.TextField(blank=True, help_text="Internal only, never shown to the customer.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Booking #{self.pk}: {self.get_service_display()} for {self.contact_name}"
