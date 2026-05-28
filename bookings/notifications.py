"""
Email and message notifications for the wedding hall booking system.

services.py calls these functions after a workflow step succeeds.
This module only sends messages — it does not change bookings.
"""

from django.core.mail import send_mail

from .models import Booking


def send_booking_confirmation_email(booking):
    """
    Send a confirmation email after a booking is confirmed.

    Args:
        booking: Booking instance (must have email and dates set).

    Returns:
        True if the email was sent, False if sending failed.
    """
    groom_name = (
        f'{booking.groom_first_name} {booking.groom_last_name}'
    )

    subject = 'Your Wedding Hall Booking Has Been Confirmed'

    message = (
        f'Dear {groom_name},\n\n'
        'Your wedding hall booking has been confirmed.\n\n'
        f'Start date: {booking.start_date}\n'
        f'End date: {booking.end_date}\n\n'
        'We look forward to hosting your event.\n\n'
        'Thank you,\n'
        'Wedding Hall Team'
    )

    # Future: send the same details via SMS or WhatsApp here.

    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=None,  # uses DEFAULT_FROM_EMAIL from settings.py
            recipient_list=[booking.email],
            fail_silently=False,
        )
        return True
    except Exception:
        # Log the error in production; for now we only report failure.
        return False
