from datetime import datetime, timezone
from uuid import UUID

from brave_service.api.v1.schemas.booking import BookingCreate


def test_booking_create_uses_uuid_event_id() -> None:
    event_id = UUID("b1b8c5a5-07fc-4ccb-99e2-a7c93409e8a7")

    booking = BookingCreate(
        eventbrite_id="booking-123",
        event_id=event_id,
        attendee_name="Test attendee",
        attendee_email="attendee@example.com",
        booking_reference="reference-123",
        booked_at=datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc),
    )

    assert booking.event_id == event_id
