"""
Business logic for the wedding hall booking system.

Views should stay thin: validate input at the HTTP layer if needed,
then call these functions. All workflow rules live here.
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import AvailableDate, Booking, BookingOperationLog
from . import validators

# Pending bookings older than this many days are expired automatically.
PENDING_BOOKING_EXPIRY_DAYS = 7


def _get_booking(booking_id):
    """Load a booking by id or raise a clear validation error."""
    try:
        return Booking.objects.get(pk=booking_id)
    except Booking.DoesNotExist:
        raise ValidationError('Booking not found.')


def _validate_booking_is_pending(booking):
    """Only pending bookings can be confirmed or rejected."""
    if booking.status != Booking.STATUS_PENDING:
        raise ValidationError('Only pending bookings can be updated this way.')


def _validate_booking_can_be_cancelled(booking):
    """Rejected and cancelled bookings cannot be cancelled again."""
    if booking.status in (
        Booking.STATUS_REJECTED,
        Booking.STATUS_CANCELLED,
    ):
        raise ValidationError('This booking cannot be cancelled.')


def _get_expired_pending_bookings():
    """Return pending bookings older than the expiry window."""
    cutoff = timezone.now() - timedelta(days=PENDING_BOOKING_EXPIRY_DAYS)
    return Booking.objects.filter(
        status=Booking.STATUS_PENDING,
        created_at__lt=cutoff,
    )


def _create_log(action, message='', booking=None):
    """Write one row to BookingOperationLog."""
    BookingOperationLog.objects.create(
        booking=booking,
        action=action,
        message=message,
    )


def _find_overlapping_pending(booking):
    """Return other pending bookings that overlap the given booking dates."""
    return Booking.objects.filter(
        status=Booking.STATUS_PENDING,
        start_date__lte=booking.end_date,
        end_date__gte=booking.start_date,
    ).exclude(pk=booking.pk)


def create_booking(data):
    """
    Create a new pending booking after all validation passes.

    Validation is delegated to validators.validate_booking_payload().

    Returns the new Booking instance.
    """
    cleaned = validators.validate_booking_payload(data)

    with transaction.atomic():
        booking = Booking.objects.create(
            groom_first_name=cleaned['groom_first_name'],
            groom_father_name=cleaned['groom_father_name'],
            groom_grandfather_name=cleaned['groom_grandfather_name'],
            groom_last_name=cleaned['groom_last_name'],
            email=cleaned['email'],
            phone=cleaned['phone'],
            start_date=cleaned['start_date'],
            end_date=cleaned['end_date'],
            status=Booking.STATUS_PENDING,
        )
        _create_log(
            booking=booking,
            action='booking created',
            message='New booking request submitted.',
        )

    return booking


def confirm_booking(booking_id):
    """
    Confirm a pending booking and auto-reject overlapping pending ones.

    Returns the confirmed Booking instance.
    """
    booking = _get_booking(booking_id)
    _validate_booking_is_pending(booking)

    with transaction.atomic():
        booking.status = Booking.STATUS_CONFIRMED
        booking.save(update_fields=['status', 'updated_at'])

        _create_log(
            booking=booking,
            action='booking confirmed',
            message='Booking was confirmed.',
        )

        for other in _find_overlapping_pending(booking):
            other.status = Booking.STATUS_REJECTED
            other.save(update_fields=['status', 'updated_at'])
            _create_log(
                booking=other,
                action='booking rejected',
                message=(
                    'Automatically rejected because another booking '
                    'was confirmed for overlapping dates.'
                ),
            )

    return booking


def reject_booking(booking_id):
    """
    Reject a pending booking manually.

    Returns the rejected Booking instance.
    """
    booking = _get_booking(booking_id)
    _validate_booking_is_pending(booking)

    with transaction.atomic():
        booking.status = Booking.STATUS_REJECTED
        booking.save(update_fields=['status', 'updated_at'])
        _create_log(
            booking=booking,
            action='booking rejected',
            message='Booking was rejected.',
        )

    return booking


def cancel_booking(booking_id):
    """
    Cancel a booking that is not already rejected or cancelled.

    Returns the cancelled Booking instance.
    """
    booking = _get_booking(booking_id)
    _validate_booking_can_be_cancelled(booking)

    with transaction.atomic():
        booking.status = Booking.STATUS_CANCELLED
        booking.save(update_fields=['status', 'updated_at'])
        _create_log(
            booking=booking,
            action='booking cancelled',
            message='Booking was cancelled.',
        )

    return booking


def add_available_date(date):
    """
    Open a single calendar day for new bookings.

    Returns the new AvailableDate instance.
    """
    if AvailableDate.objects.filter(date=date).exists():
        raise ValidationError('This date is already open for booking.')

    with transaction.atomic():
        available_date = AvailableDate.objects.create(date=date)
        _create_log(
            action='available date added',
            message=f'Date {date} is now open for booking.',
        )

    return available_date


def remove_available_date(date):
    """
    Close a calendar day so it can no longer be booked.

    Returns None.
    """
    if not AvailableDate.objects.filter(date=date).exists():
        raise ValidationError('This date is not open for booking.')

    with transaction.atomic():
        AvailableDate.objects.filter(date=date).delete()
        _create_log(
            action='available date removed',
            message=f'Date {date} is no longer open for booking.',
        )


def check_availability(start_date, end_date):
    """
    Check whether a date range can be booked right now.

    Returns:
        {"available": True}
        or
        {"available": False, "reason": "..."}
    """
    try:
        validators.validate_booking_dates(start_date, end_date)
        validators.validate_available_dates(start_date, end_date)
        validators.validate_no_overlap(start_date, end_date)
        return {'available': True}
    except ValidationError as error:
        return {
            'available': False,
            'reason': error.messages[0],
        }


def expire_pending_bookings():
    """
    Reject pending bookings that have been waiting too long.

    Returns the number of bookings that were expired.
    """
    expired_bookings = _get_expired_pending_bookings()
    count = 0

    for booking in expired_bookings:
        with transaction.atomic():
            booking.status = Booking.STATUS_REJECTED
            booking.save(update_fields=['status', 'updated_at'])
            _create_log(
                booking=booking,
                action='booking rejected',
                message='Automatically rejected because the request expired.',
            )
            count += 1

    return count
