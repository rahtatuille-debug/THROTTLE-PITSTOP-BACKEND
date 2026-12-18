from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from .emails import send_password_reset
from .models import Address, Bike, User, WishlistItem
from .serializers import (
    AddressSerializer,
    BikeSerializer,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
    WishlistItemSerializer,
    normalize_email,
    tokens_for,
)

LOGIN_FAILURE_LIMIT = 8
LOGIN_LOCKOUT_SECONDS = 15 * 60


def revoke_refresh_tokens(user):
    """Sign the account out everywhere: blacklist every refresh token it holds.

    Access tokens are short-lived (15 minutes) and lapse on their own.
    """
    for token in OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True):
        BlacklistedToken.objects.get_or_create(token=token)


def session_payload(user, tokens):
    return {"user": UserSerializer(user).data, **tokens}


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ - customer sign-up. Signs the new customer in."""
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(session_payload(user, tokens_for(user)), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """POST /api/auth/login/ {email, password} -> {user, access, refresh}.

    After LOGIN_FAILURE_LIMIT wrong passwords for one email, that email is
    locked out for 15 minutes, on top of the per-IP rate limit.
    """
    permission_classes = [permissions.AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        key = f"login-failures:{normalize_email(request.data.get('email'))}"
        if cache.get(key, 0) >= LOGIN_FAILURE_LIMIT:
            raise Throttled(detail="Too many attempts. Try again in 15 minutes, or reset your password.")
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            cache.set(key, cache.get(key, 0) + 1, LOGIN_LOCKOUT_SECONDS)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        cache.delete(key)
        user = serializer.validated_data["user"]
        return Response(session_payload(user, tokens_for(user)))


class RefreshView(TokenRefreshView):
    """POST /api/auth/refresh/ {refresh} -> {access}."""
    throttle_scope = "auth"


class LogoutView(APIView):
    """POST /api/auth/logout/ {refresh} - revokes that refresh token."""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            RefreshToken(request.data.get("refresh", "")).blacklist()
        except TokenError:
            pass  # already expired or revoked: signed out either way
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    """GET / PATCH /api/auth/me/ - the signed-in customer's own profile."""
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch", "options"]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    """POST /api/auth/password/ {current_password, new_password}.

    Signs every other device out and returns fresh tokens for this one.
    """
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        revoke_refresh_tokens(user)
        return Response(session_payload(user, tokens_for(user)))


class PasswordResetRequestView(APIView):
    """POST /api/auth/password-reset/ {email} - emails a reset link.

    Always answers the same way, so it can't be used to find out who has an
    account.
    """
    permission_classes = [permissions.AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = normalize_email(serializer.validated_data["email"])
        user = (
            User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email), is_active=True)
            .exclude(email="")
            .order_by("id")
            .first()
        )
        if user and user.has_usable_password():
            send_password_reset(user)
        return Response(
            {"detail": "If there's an account for that email, we've sent a link to reset the password."},
            status=status.HTTP_202_ACCEPTED,
        )


class PasswordResetConfirmView(APIView):
    """POST /api/auth/password-reset/confirm/ {uid, token, new_password}."""
    permission_classes = [permissions.AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        revoke_refresh_tokens(user)
        return Response(session_payload(user, tokens_for(user)))


class DeleteAccountView(APIView):
    """POST /api/auth/delete/ {password} - closes the account.

    Personal details, addresses, bikes and saved gear are removed and the
    account can't sign in again. Orders and bookings stay for the shop's
    records (they hold their own copy of the delivery details), and open
    bookings are cancelled.
    """
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        from apps.workshop.models import Booking  # avoid an import cycle at load time

        Booking.objects.filter(user=user, status__in=Booking.OPEN_STATUSES).update(status=Booking.STATUS_CANCELLED)
        user.addresses.all().delete()
        user.bikes.all().delete()
        user.wishlist.all().delete()
        revoke_refresh_tokens(user)
        user.username = f"deleted-{user.pk}"
        user.email = ""
        user.first_name = ""
        user.last_name = ""
        user.phone_number = ""
        user.is_active = False
        user.set_unusable_password()
        user.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OwnedViewSet(viewsets.ModelViewSet):
    """CRUD over the signed-in customer's own rows, never anyone else's."""
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None
    http_method_names = ["get", "post", "patch", "delete", "options"]

    def get_queryset(self):
        return self.serializer_class.Meta.model.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AddressViewSet(OwnedViewSet):
    """/api/account/addresses/ - saved delivery addresses."""
    serializer_class = AddressSerializer


class BikeViewSet(OwnedViewSet):
    """/api/account/bikes/ - the customer's garage."""
    serializer_class = BikeSerializer


class WishlistView(generics.ListCreateAPIView):
    """GET /api/account/wishlist/ and POST {product_id} (saving twice is fine)."""
    serializer_class = WishlistItemSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return (
            WishlistItem.objects.filter(user=self.request.user, product__is_active=True)
            .select_related("product__category")
            .prefetch_related("product__images")
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item, created = WishlistItem.objects.get_or_create(
            user=request.user, product=serializer.validated_data["product"],
        )
        return Response(
            self.get_serializer(item).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WishlistItemView(APIView):
    """DELETE /api/account/wishlist/<product_id>/."""
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, product_id):
        WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
