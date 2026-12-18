from django.contrib.auth import password_validation
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import update_last_login
from django.contrib.auth.tokens import default_token_generator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.catalog.models import Product
from apps.catalog.serializers import ProductListSerializer

from .models import MAX_PER_CUSTOMER, Address, Bike, User, WishlistItem
from .validators import clean_phone

WRONG_LOGIN = "That email and password don't match an account."


def normalize_email(value):
    return (value or "").strip().lower()


def email_taken(email, exclude=None):
    users = User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email))
    if exclude is not None:
        users = users.exclude(pk=exclude.pk)
    return users.exists()


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def check_new_password(password, user):
    try:
        password_validation.validate_password(password, user=user)
    except Exception as err:  # django.core.exceptions.ValidationError
        raise serializers.ValidationError(list(getattr(err, "messages", [str(err)])))
    return password


class UserSerializer(serializers.ModelSerializer):
    """The signed-in customer's own profile."""

    current_password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "phone_number", "date_joined", "current_password")
        read_only_fields = ("id", "date_joined")
        extra_kwargs = {"first_name": {"required": False}, "email": {"required": False}}

    def validate_phone_number(self, value):
        return clean_phone(value, required=False)

    def validate_email(self, value):
        email = normalize_email(value)
        if not email:
            raise serializers.ValidationError("Enter your email.")
        if email_taken(email, exclude=self.instance):
            raise serializers.ValidationError("Another account already uses this email.")
        return email

    def validate(self, attrs):
        user = self.instance
        new_email = attrs.get("email")
        if new_email and new_email != normalize_email(user.email):
            if not user.check_password(attrs.get("current_password") or ""):
                raise serializers.ValidationError({"current_password": "Enter your current password to change your email."})
        attrs.pop("current_password", None)
        return attrs

    def update(self, user, validated_data):
        new_email = validated_data.get("email")
        if new_email and user.username.lower() == normalize_email(user.email):
            # Customer accounts keep username == email.
            validated_data["username"] = new_email
        return super().update(user, validated_data)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "phone_number", "password")
        extra_kwargs = {
            "email": {"required": True, "allow_blank": False},
            "first_name": {"required": True, "allow_blank": False},
        }

    def validate_email(self, value):
        email = normalize_email(value)
        if email_taken(email):
            raise serializers.ValidationError(
                "There's already an account with this email. Sign in, or reset your password if you've forgotten it."
            )
        return email

    def validate_phone_number(self, value):
        return clean_phone(value, required=False)

    def validate(self, attrs):
        candidate = User(email=attrs.get("email", ""), first_name=attrs.get("first_name", ""),
                         last_name=attrs.get("last_name", ""), username=attrs.get("email", ""))
        try:
            check_new_password(attrs.get("password", ""), candidate)
        except serializers.ValidationError as err:
            raise serializers.ValidationError({"password": err.detail})
        return attrs

    def create(self, validated_data):
        email = validated_data["email"]
        try:
            with transaction.atomic():
                return User.objects.create_user(username=email, **validated_data)
        except IntegrityError:
            raise serializers.ValidationError({"email": ["There's already an account with this email."]})


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(style={"input_type": "password"})

    def validate(self, attrs):
        email = normalize_email(attrs["email"])
        user = (
            User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email), is_active=True)
            .order_by("id")
            .first()
        )
        if user is None:
            make_password(attrs["password"])  # same work as a real check, so timing doesn't reveal accounts
            raise serializers.ValidationError(WRONG_LOGIN)
        if not user.check_password(attrs["password"]):
            raise serializers.ValidationError(WRONG_LOGIN)
        update_last_login(None, user)
        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField()

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("That isn't your current password.")
        return value

    def validate_new_password(self, value):
        return check_new_password(value, self.context["request"].user)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField()

    def validate(self, attrs):
        invalid = serializers.ValidationError(
            {"token": "This reset link has expired or already been used. Ask for a new one."}
        )
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(attrs["uid"])), is_active=True)
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            raise invalid
        if not default_token_generator.check_token(user, attrs["token"]):
            raise invalid
        try:
            check_new_password(attrs["new_password"], user)
        except serializers.ValidationError as err:
            raise serializers.ValidationError({"new_password": err.detail})
        attrs["user"] = user
        return attrs


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField()

    def validate_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("That isn't your password.")
        return value


class LimitedPerCustomer:
    """Mixin: stop one account saving more than MAX_PER_CUSTOMER of a thing."""

    limit_message = "You can save up to {limit}."

    def validate(self, attrs):
        if self.instance is None:
            user = self.context["request"].user
            if self.Meta.model.objects.filter(user=user).count() >= MAX_PER_CUSTOMER:
                raise serializers.ValidationError(self.limit_message.format(limit=MAX_PER_CUSTOMER))
        return super().validate(attrs)


class AddressSerializer(LimitedPerCustomer, serializers.ModelSerializer):
    limit_message = "You can save up to {limit} addresses. Delete one first."

    class Meta:
        model = Address
        fields = ("id", "label", "recipient_name", "phone", "address", "directions", "is_default", "updated_at")
        read_only_fields = ("id", "updated_at")

    def validate_phone(self, value):
        return clean_phone(value)


class BikeSerializer(LimitedPerCustomer, serializers.ModelSerializer):
    limit_message = "You can keep up to {limit} bikes in your garage."
    label = serializers.CharField(read_only=True)

    class Meta:
        model = Bike
        fields = ("id", "make", "model", "year", "nickname", "registration", "notes", "label", "created_at")
        read_only_fields = ("id", "created_at")

    def validate_year(self, value):
        if value is not None and value > timezone.now().year + 1:
            raise serializers.ValidationError("That year is in the future.")
        return value

    def validate_registration(self, value):
        return value.strip().upper()


class WishlistItemSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        source="product", queryset=Product.objects.filter(is_active=True), write_only=True,
    )

    class Meta:
        model = WishlistItem
        fields = ("product", "product_id", "created_at")
        read_only_fields = ("created_at",)
