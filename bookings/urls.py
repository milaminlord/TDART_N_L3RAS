"""
URL routes for the bookings app.

Wire this file into the project urls.py, for example:
    path('api/', include('bookings.urls'))
That makes the create endpoint: POST /api/bookings/create/
"""

from django.urls import path

from . import views

app_name = 'bookings'

urlpatterns = [
    # POST — submit a new wedding hall booking request
    path(
        'bookings/create/',
        views.BookingCreateView.as_view(),
        name='booking-create',
    ),
]
