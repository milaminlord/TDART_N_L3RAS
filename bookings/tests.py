"""
Tests for the wedding hall booking system.

Each test class focuses on one area of behavior.
"""

from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from . import validators
from .models import AvailableDate, Booking


class BookingOverlapValidationTests(TestCase):
    """
    Verify that two active bookings cannot use overlapping dates.

    Uses validators.validate_no_overlap() — the same check run inside
    services.create_booking() via validate_booking_payload().
    """

    def setUp(self):
        """
        Prepare open calendar days and one confirmed booking: 10 → 12 June.
        """
        # Days 9–15 are open (covers every overlap example below).
        for day in range(9, 16):
            AvailableDate.objects.create(date=date(2026, 6, day))

        self.existing_start = date(2026, 6, 10)
        self.existing_end = date(2026, 6, 12)

        # One active booking already holds 10 → 12.
        Booking.objects.create(
            groom_first_name='Ali',
            groom_father_name='Hassan',
            groom_grandfather_name='Omar',
            groom_last_name='Saleh',
            email='ali@example.com',
            phone='12345678',
            start_date=self.existing_start,
            end_date=self.existing_end,
            status=Booking.STATUS_CONFIRMED,
        )

    def test_rejects_overlap_when_new_range_starts_inside_existing(self):
        """
        Existing: 10 → 12. New: 11 → 13 (overlaps in the middle).

        Protects against double-booking when the second range starts later
        but still collides with the first range.
        """
        with self.assertRaises(ValidationError):
            validators.validate_no_overlap(
                date(2026, 6, 11),
                date(2026, 6, 13),
            )

    def test_rejects_overlap_when_new_range_ends_inside_existing(self):
        """
        Existing: 10 → 12. New: 9 → 10 (overlaps at the start).

        Protects against a booking that ends on another booking's start day.
        """
        with self.assertRaises(ValidationError):
            validators.validate_no_overlap(
                date(2026, 6, 9),
                date(2026, 6, 10),
            )

    def test_rejects_overlap_when_new_range_starts_on_existing_end_day(self):
        """
        Existing: 10 → 12. New: 12 → 15 (shares the last day).

        Protects against same-day handoffs being treated as non-overlapping.
        Inclusive dates mean day 12 cannot be booked twice.
        """
        with self.assertRaises(ValidationError):
            validators.validate_no_overlap(
                date(2026, 6, 12),
                date(2026, 6, 15),
            )
