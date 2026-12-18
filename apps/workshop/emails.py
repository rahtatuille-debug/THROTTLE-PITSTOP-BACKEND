from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.formats import date_format


def notify_shop_of_booking(booking):
    if not settings.SHOP_NOTIFICATION_EMAIL:
        return
    lines = [
        f"New workshop booking #{booking.pk}",
        "",
        f"Service: {booking.get_service_display()}",
        f"Preferred: {date_format(booking.preferred_date, 'l j F')}, {booking.get_preferred_time_display()}",
        f"Customer: {booking.contact_name}, {booking.contact_phone}",
    ]
    if booking.bike_description:
        lines.append(f"Bike: {booking.bike_description}")
    if booking.product_id:
        lines.append(f"Fitting: {booking.product.name}")
    if booking.details:
        lines += ["", booking.details]
    lines += ["", "Confirm a time in admin: Workshop > Bookings."]
    send_mail(
        subject=f"Booking #{booking.pk}: {booking.get_service_display()}, {booking.contact_name}",
        message="\n".join(lines),
        from_email=None,
        recipient_list=[settings.SHOP_NOTIFICATION_EMAIL],
        fail_silently=True,
    )


def notify_customer_of_status(booking):
    """Email the customer when staff confirm the booking or the bike is ready."""
    user = booking.user
    if not user or not user.email:
        return
    name = user.first_name or "there"
    if booking.status == booking.STATUS_CONFIRMED:
        when = (
            date_format(timezone.localtime(booking.confirmed_for), "l j F, g:i a")
            if booking.confirmed_for
            else f"{date_format(booking.preferred_date, 'l j F')}, {booking.get_preferred_time_display().lower()}"
        )
        subject = f"Your workshop booking is confirmed: {when}"
        body = f"Hi {name},\n\nYour {booking.get_service_display().lower()} booking is confirmed for {when}."
    elif booking.status == booking.STATUS_READY:
        subject = "Your bike is ready to collect"
        body = f"Hi {name},\n\nYour bike is ready to collect from the workshop."
    else:
        return
    if booking.shop_message:
        body += f"\n\nFrom the workshop: {booking.shop_message}"
    body += (
        f"\n\nSee your booking: {settings.FRONTEND_URL}/account/bookings\n\n"
        "Throttle Pitstop, Anwar Center, Karen"
    )
    send_mail(subject, body, None, [user.email], fail_silently=True)
