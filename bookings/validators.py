"""
Validation helpers for the wedding hall booking system.

This module checks input and reads the database to detect conflicts.
It does not create, update, or delete records — that belongs in services.py.
"""

import re
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.core.validators import validate_email as django_validate_email
from django.utils.html import strip_tags

from .models import AvailableDate, Booking

# Bookings are checked against pending and confirmed rows only.
ACTIVE_BOOKING_STATUSES = [
    Booking.STATUS_PENDING,
    Booking.STATUS_CONFIRMED,
]

REQUIRED_BOOKING_FIELDS = [
    'groom_first_name',
    'groom_father_name',
    'groom_grandfather_name',
    'groom_last_name',
    'email',
    'phone',
    'start_date',
    'end_date',
]

NAME_FIELDS = [
    'groom_first_name',
    'groom_father_name',
    'groom_grandfather_name',
    'groom_last_name',
]

# Phone must be digits only after cleanup (local convention).
MIN_PHONE_LENGTH = 8
MAX_PHONE_LENGTH = 15

# A single booking may cover at most this many calendar days (inclusive).
MAX_BOOKING_DAYS = 7


def validate_required_fields(data):
    """
    Ensure every required booking field is present and not empty.

    Raises ValidationError when a field is missing or blank.
    """
    for field in REQUIRED_BOOKING_FIELDS:
        if field not in data:
            raise ValidationError(f'Missing required field: {field}.')

        value = data[field]
        if value is None or value == '':
            raise ValidationError(f'{field} cannot be empty.')


def validate_booking_dates(start_date, end_date):
    """
    Check that the booking date range is allowed.

    Rules:
    - start_date must not be after end_date
    - neither date may be in the past
    - the range may not be longer than MAX_BOOKING_DAYS (inclusive)

    Raises ValidationError when any rule fails.
    """
    if start_date > end_date:
        raise ValidationError('start_date cannot be after end_date.')

    today = date.today()

    if start_date < today:
        raise ValidationError('start_date cannot be in the past.')

    if end_date < today:
        raise ValidationError('end_date cannot be in the past.')

    number_of_days = (end_date - start_date).days + 1

    if number_of_days > MAX_BOOKING_DAYS:
        raise ValidationError(
            f'A booking cannot be longer than {MAX_BOOKING_DAYS} days.'
        )


def validate_available_dates(start_date, end_date):
    """
    Ensure every calendar day in the range is open in AvailableDate.

    Raises ValidationError when at least one day is not available.
    """
    current = start_date

    while current <= end_date:
        if not AvailableDate.objects.filter(date=current).exists():
            raise ValidationError(f'{current} is not open for booking.')
        current += timedelta(days=1)


def validate_no_overlap(start_date, end_date, exclude_booking_id=None):
    """
    Reject date ranges that overlap pending or confirmed bookings.

    Rejected and cancelled bookings are ignored.

    Overlap rule (inclusive dates):
    existing.start <= new.end AND existing.end >= new.start

    Raises ValidationError when overlap exists.
    """
    overlapping = Booking.objects.filter(
        status__in=ACTIVE_BOOKING_STATUSES,
        start_date__lte=end_date,
        end_date__gte=start_date,
    )

    if exclude_booking_id is not None:
        overlapping = overlapping.exclude(pk=exclude_booking_id)

    if overlapping.exists():
        raise ValidationError('Dates overlap with an existing booking.')


def validate_phone(phone):
    """
    Check phone format and return a normalized value.

    Steps:
    - remove spaces
    - keep digits only
    - check length

    Returns the cleaned phone string.
    Raises ValidationError when invalid.
    """
    if phone is None or phone == '':
        raise ValidationError('phone cannot be empty.')

    cleaned = str(phone).replace(' ', '')

    if not cleaned.isdigit():
        raise ValidationError('Phone number must contain digits only.')

    if len(cleaned) < MIN_PHONE_LENGTH or len(cleaned) > MAX_PHONE_LENGTH:
        raise ValidationError(
            f'Phone number must be between {MIN_PHONE_LENGTH} '
            f'and {MAX_PHONE_LENGTH} digits.'
        )

    return cleaned


def validate_email(email):
    """
    Check email format and return a normalized value (lowercase, trimmed).

    Raises ValidationError when the format is invalid.
    """
    if email is None or email == '':
        raise ValidationError('email cannot be empty.')

    normalized = str(email).strip().lower()

    try:
        django_validate_email(normalized)
    except ValidationError:
        raise ValidationError('Enter a valid email address.')

    return normalized


def validate_duplicate_phone(phone, exclude_booking_id=None):
    """
    Prevent the same phone from being used on another active booking.

    Ignores rejected and cancelled bookings.

    Raises ValidationError when a duplicate exists.
    """
    duplicates = Booking.objects.filter(
        phone=phone,
        status__in=ACTIVE_BOOKING_STATUSES,
    )

    if exclude_booking_id is not None:
        duplicates = duplicates.exclude(pk=exclude_booking_id)

    if duplicates.exists():
        raise ValidationError('This phone number is already used on a booking.')


def validate_duplicate_groom(
    first_name,
    father_name,
    grandfather_name,
    last_name,
    exclude_booking_id=None,
):
    """
    Prevent the same groom (all four name parts) from booking twice.

    Ignores rejected and cancelled bookings.

    Raises ValidationError when a duplicate exists.
    """
    duplicates = Booking.objects.filter(
        groom_first_name=first_name,
        groom_father_name=father_name,
        groom_grandfather_name=grandfather_name,
        groom_last_name=last_name,
        status__in=ACTIVE_BOOKING_STATUSES,
    )

    if exclude_booking_id is not None:
        duplicates = duplicates.exclude(pk=exclude_booking_id)

    if duplicates.exists():
        raise ValidationError('This groom already has an active booking.')


def sanitize_names(data):
    """
    Clean groom name fields in a copy of the input dict.

    For each name field:
    - strip HTML/script tags
    - trim and collapse extra spaces
    - remove characters that are not letters, spaces, hyphens, or apostrophes

    Returns a new dict; the original data is not modified.
    """
    cleaned = dict(data)

    for field in NAME_FIELDS:
        value = cleaned.get(field)
        if value is None:
            continue

        value = strip_tags(str(value))
        value = ' '.join(value.split())
        value = re.sub(r"[^a-zA-Z\u0600-\u06FF\s\-']", '', value)
        cleaned[field] = value.strip()

    return cleaned


def validate_booking_payload(data):
    """
    Run the full booking validation pipeline and return cleaned data.

    Order:
    1. required fields
    2. sanitize names
    3. email and phone format
    4. booking dates
    5. open calendar days
    6. overlap check
    7. duplicate phone and groom

    Returns a dict ready for services.py to save.
    Raises ValidationError on the first failed check.
    """
    validate_required_fields(data)

    cleaned = sanitize_names(data)

    cleaned['email'] = validate_email(cleaned['email'])
    cleaned['phone'] = validate_phone(cleaned['phone'])

    validate_booking_dates(cleaned['start_date'], cleaned['end_date'])
    validate_available_dates(cleaned['start_date'], cleaned['end_date'])
    validate_no_overlap(cleaned['start_date'], cleaned['end_date'])
    validate_duplicate_phone(cleaned['phone'])
    validate_duplicate_groom(
        cleaned['groom_first_name'],
        cleaned['groom_father_name'],
        cleaned['groom_grandfather_name'],
        cleaned['groom_last_name'],
    )

    return cleaned
