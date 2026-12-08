from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from brave_service.database.connection import Base
from brave_service.database.models import Booking, Event
from brave_service.services.registration import (
    EventbriteCheckoutRequiredError,
    EventRegistrationCommand,
    EventRegistrationService,
)

EVENT_ID = UUID("b1b8c5a5-07fc-4ccb-99e2-a7c93409e8a7")


def registration_command() -> EventRegistrationCommand:
    return EventRegistrationCommand(
        event_id=EVENT_ID,
        attendee_name="Test attendee",
        attendee_email="attendee@example.com",
        attendee_phone=None,
    )


def event() -> Event:
    return Event(
        id=EVENT_ID,
        name="Community meetup",
        starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
    )


def test_register_creates_booking_without_eventbrite_account_data(
    db_session: Mock,
) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = event()

    booking = EventRegistrationService(db_session).register(registration_command())

    assert isinstance(booking, Booking)
    assert booking.event_id == EVENT_ID
    assert booking.eventbrite_id is None
    assert booking.attendee_email == "attendee@example.com"
    assert booking.status == "pending"
    assert booking.booking_reference == str(booking.id)
    assert booking.booked_at.tzinfo == timezone.utc
    db_session.add.assert_called_once_with(booking)
    db_session.commit.assert_called_once_with()
    db_session.refresh.assert_called_once_with(booking)


def test_register_persists_booking_without_eventbrite_id() -> None:
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db_session:
            event = Event(
                name="Community meetup",
                starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            )
            db_session.add(event)
            db_session.commit()
            db_session.refresh(event)

            booking = EventRegistrationService(db_session).register(
                EventRegistrationCommand(
                    event_id=event.id,
                    attendee_name="Test attendee",
                    attendee_email="attendee@example.com",
                    attendee_phone=None,
                )
            )

            assert booking.eventbrite_id is None
            assert booking.event_id == event.id
            assert db_session.get(Booking, booking.id) is not None
    finally:
        engine.dispose()


def test_register_rejects_unknown_event(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(ValueError, match="Event not found"):
        EventRegistrationService(db_session).register(registration_command())

    db_session.add.assert_not_called()
    db_session.commit.assert_not_called()


def test_register_rejects_event_with_eventbrite_checkout(
    db_session: Mock,
) -> None:
    event_with_checkout = event()
    event_with_checkout.eventbrite_url = (
        "https://www.eventbrite.com/e/community-meetup-123"
    )
    db_session.query.return_value.filter.return_value.first.return_value = (
        event_with_checkout
    )

    with pytest.raises(
        EventbriteCheckoutRequiredError,
        match="Register for this event through Eventbrite",
    ):
        EventRegistrationService(db_session).register(registration_command())

    db_session.add.assert_not_called()
    db_session.commit.assert_not_called()


def test_register_rolls_back_on_database_error(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = event()
    db_session.commit.side_effect = OSError("database unavailable")

    with pytest.raises(RuntimeError, match="registering for event"):
        EventRegistrationService(db_session).register(registration_command())

    db_session.rollback.assert_called_once_with()
