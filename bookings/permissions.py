"""
Custom permission classes for the wedding hall booking API.

Permissions answer: "Is this user allowed to call this endpoint?"
They do not validate booking data — that stays in validators.py.
"""

from rest_framework.permissions import BasePermission


class IsAdminUserPermission(BasePermission):
    """
    Allow only authenticated staff or superuser accounts.

    Used on admin-only endpoints (confirm booking, manage dates, etc.).
    """

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        # Hall owner / staff use is_staff; superuser is the Django admin account.
        return user.is_staff or user.is_superuser
