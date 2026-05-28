"""
API views for the wedding hall booking system.

Views stay thin: parse the request, call serializers and services, return JSON.
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import BookingCreateSerializer


def _format_validation_error(error):
    """Turn a Django ValidationError into a JSON-friendly errors dict."""
    if hasattr(error, 'message_dict'):
        return error.message_dict
    return {'detail': list(error.messages)}


class BookingCreateView(APIView):
    """
    POST: create a new pending booking.

    Flow:
    1. Validate request body with BookingCreateSerializer
    2. Call services.create_booking()
    3. Return success or error JSON
    """

    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {
                    'success': False,
                    'message': 'Validation failed.',
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            booking = services.create_booking(serializer.validated_data)
        except ValidationError as error:
            return Response(
                {
                    'success': False,
                    'message': 'Validation failed.',
                    'errors': _format_validation_error(error),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'success': True,
                'message': 'Booking created successfully.',
                'data': BookingCreateSerializer(booking).data,
            },
            status=status.HTTP_201_CREATED,
        )
