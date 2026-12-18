from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Bike
from apps.accounts.validators import clean_phone
from apps.catalog.models import Product

from .models import Booking

BOOKING_WINDOW_DAYS = 60
MAX_OPEN_BOOKINGS = 3


class BookingSerializer(serializers.ModelSerializer):
    service_label = serializers.CharField(source="get_service_display", read_only=True)
    time_label = serializers.CharField(source="get_preferred_time_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    bike = serializers.PrimaryKeyRelatedField(queryset=Bike.objects.none(), required=False, allow_null=True)
    product = serializers.SlugRelatedField(
        slug_field="slug", queryset=Product.objects.filter(is_active=True), required=False, allow_null=True,
    )
    product_name = serializers.CharField(source="product.name", read_only=True, default=None)
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = (
            "id", "service", "service_label", "bike", "bike_description", "product", "product_name",
            "preferred_date", "preferred_time", "time_label", "details", "contact_name", "contact_phone",
            "status", "status_label", "confirmed_for", "shop_message", "can_cancel", "created_at",
        )
        read_only_fields = (
            "id", "bike_description", "status", "confirmed_for", "shop_message", "created_at",
        )
        extra_kwargs = {"contact_name": {"required": False}, "contact_phone": {"required": False}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            self.fields["bike"].queryset = Bike.objects.filter(user=request.user)

    def get_can_cancel(self, booking):
        return booking.status in Booking.CANCELLABLE_STATUSES

    def validate_preferred_date(self, value):
        today = timezone.localdate()
        if value < today:
            raise serializers.ValidationError("Pick today or a later day.")
        if value > today + timedelta(days=BOOKING_WINDOW_DAYS):
            raise serializers.ValidationError(f"Bookings open up to {BOOKING_WINDOW_DAYS} days ahead.")
        if value.weekday() == 6:
            raise serializers.ValidationError("The workshop is closed on Sundays.")
        return value

    def validate_contact_phone(self, value):
        return clean_phone(value, required=False)

    def validate(self, attrs):
        user = self.context["request"].user
        if self.instance is None:
            open_count = Booking.objects.filter(user=user, status__in=Booking.OPEN_STATUSES).count()
            if open_count >= MAX_OPEN_BOOKINGS:
                raise serializers.ValidationError(
                    f"You already have {open_count} open bookings. Call the shop to add another."
                )
            attrs["contact_name"] = (attrs.get("contact_name") or user.get_full_name() or user.email).strip()
            attrs["contact_phone"] = attrs.get("contact_phone") or user.phone_number
            if not attrs["contact_phone"]:
                raise serializers.ValidationError({"contact_phone": "Add a phone number so the workshop can reach you."})
            if attrs.get("bike"):
                attrs["bike_description"] = attrs["bike"].label
        return attrs


class BookingOptionsSerializer(serializers.Serializer):
    """The choices the booking form offers."""

    @staticmethod
    def payload():
        return {
            "services": [{"value": v, "label": label} for v, label in Booking.SERVICES],
            "times": [{"value": v, "label": label} for v, label in Booking.TIMES],
            "window_days": BOOKING_WINDOW_DAYS,
            "closed_weekdays": [6],
        }
