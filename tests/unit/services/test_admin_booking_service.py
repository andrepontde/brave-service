from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import pytest

from brave_service.database.models import Booking
from brave_service.services.admin.booking_models import UpdateBookingCommand
from brave_service.services.admin.booking_service import AdminBookingService

BOOKING_ID = UUID("ab2a4540-f0e0-4d12-96aa-450121f82f21")
EVENT_ID = UUID("b1b8c5a5-07fc-4ccb-99e2-a7c93409e8a7")


def booking() -> Booking:
    return Booking(
        id=BOOKING_ID,
        event_id=EVENT_ID,
        eventbrite_id=None,
        attendee_name="Test attendee",
        attendee_email="attendee@example.com",
        attendee_phone="555-0100",
        status="pending",
        booking_reference=str(BOOKING_ID),
        booked_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
        eventbrite_metadata=None,
    )


def test_list_bookings_returns_bookings(db_session: Mock) -> None:
    expected = [booking()]
    db_session.query.return_value.order_by.return_value.all.return_value = expected

    result = AdminBookingService(db_session).list_bookings()

    assert result == expected


def test_get_booking_returns_not_found(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(LookupError, match="Booking not found"):
        AdminBookingService(db_session).get_booking(BOOKING_ID)


def test_update_booking_changes_supplied_fields_only(db_session: Mock) -> None:
    existing = booking()
    db_session.query.return_value.filter.return_value.first.return_value = existing

    result = AdminBookingService(db_session).update_booking(
        BOOKING_ID,
        UpdateBookingCommand(changes={"status": "confirmed"}),
    )

    assert result.status == "confirmed"
    assert result.attendee_name == "Test attendee"
    db_session.commit.assert_called_once_with()
    db_session.refresh.assert_called_once_with(existing)


def test_update_booking_rejects_null_required_fields(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = booking()

    with pytest.raises(ValueError, match="cannot be null"):
        AdminBookingService(db_session).update_booking(
            BOOKING_ID,
            UpdateBookingCommand(changes={"status": None}),
        )

    db_session.commit.assert_not_called()


def test_delete_booking_deletes_and_commits(db_session: Mock) -> None:
    existing = booking()
    db_session.query.return_value.filter.return_value.first.return_value = existing

    AdminBookingService(db_session).delete_booking(BOOKING_ID)

    db_session.delete.assert_called_once_with(existing)
    db_session.commit.assert_called_once_with()
