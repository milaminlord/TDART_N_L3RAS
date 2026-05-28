"""
Database models for the wedding hall booking system.

This file defines structure only — no business rules or workflow logic.
"""

import uuid

from django.db import models


class AvailableDate(models.Model):
    """
    A calendar day when the hall accepts new bookings.

    Admins add dates here; customers can only book within open days.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    # unique=True prevents the same day from being added twice.
    date = models.DateField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return str(self.date)


class Booking(models.Model):
    """
    A wedding hall booking request submitted by a customer.

    Status tracks where the request is in the review workflow.
    """

    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_REJECTED = 'rejected'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_REJECTED, 'Rejected'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # Groom name (split into parts for local naming conventions).
    groom_first_name = models.CharField(max_length=100)
    groom_father_name = models.CharField(max_length=100)
    groom_grandfather_name = models.CharField(max_length=100)
    groom_last_name = models.CharField(max_length=100)

    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=20)

    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return (
            f'{self.groom_first_name} {self.groom_last_name} '
            f'({self.start_date} – {self.end_date}) [{self.status}]'
        )


class BookingOperationLog(models.Model):
    """
    An audit entry for something that happened to a booking.

    Examples: created, confirmed, rejected, cancelled.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    # Nullable so admin actions (e.g. opening a date) can be logged without a booking.
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name='operation_logs',
        null=True,
        blank=True,
    )
    action = models.CharField(max_length=50)
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action} — {self.booking_id} ({self.created_at})'
