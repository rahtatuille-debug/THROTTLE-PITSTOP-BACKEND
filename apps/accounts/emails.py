from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def password_reset_link(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return f"{settings.FRONTEND_URL}/account/reset-password?uid={uid}&token={token}"


def send_password_reset(user):
    hours = settings.PASSWORD_RESET_TIMEOUT // 3600
    name = user.first_name or "there"
    send_mail(
        subject="Reset your Throttle Pitstop password",
        message=(
            f"Hi {name},\n\n"
            "Someone (hopefully you) asked to reset the password for your Throttle Pitstop account.\n"
            f"Choose a new one here within {hours} hours:\n\n"
            f"{password_reset_link(user)}\n\n"
            "If you didn't ask for this, ignore this email and your password stays the same.\n\n"
            "Throttle Pitstop, Anwar Center, Karen"
        ),
        from_email=None,
        recipient_list=[user.email],
        fail_silently=True,
    )
