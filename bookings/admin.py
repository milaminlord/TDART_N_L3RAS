"""
Django admin configuration for the wedding hall booking system.

Staff use this panel to manage open dates and bookings without writing API calls.
"""

from django.contrib import admin

from .models import AvailableDate


@admin.register(AvailableDate)
class AvailableDateAdmin(admin.ModelAdmin):
    """
    Manage calendar days that are open for customer bookings.

    The hall owner can add or remove dates here.
    """

    # Columns shown in the list page
    list_display = ['date', 'created_at']

    # Newest/open days: sort from earliest date upward
    ordering = ['date']

    # Search box matches the date field
    search_fields = ['date']

    # Set automatically when a row is created — not editable
    readonly_fields = ['created_at']
