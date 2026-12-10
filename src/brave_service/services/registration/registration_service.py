from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from brave_service.database.models import Booking, Event

from .commands import EventRegistrationCommand


class EventbriteCheckoutRequiredError(ValueError):
    """Raised when an event must be registered for through Eventbrite."""


class EventRegistrationService:
    def __init__(self, db: Session):
        self.db = db

    def register(self, command: EventRegistrationCommand) -> Booking:
        try:
            event = (
                self.db.query(Event)
                .filter(Event.id == command.event_id)
                .first()
            )
        except (OSError, SQLAlchemyError) as error:
            raise RuntimeError(
                "Unexpected error occurred while checking event registration"
            ) from error

        if event is None:
            raise ValueError("Event not found")
        if event.eventbrite_url:
            raise EventbriteCheckoutRequiredError(
                "Register for this event through Eventbrite"
            )

        booking_id = uuid4()
        booking = Booking(
            id=booking_id,
            event_id=event.id,
            eventbrite_id=None,
            attendee_name=command.attendee_name,
            attendee_email=command.attendee_email,
            attendee_phone=command.attendee_phone,
            status=command.status,
            booking_reference=str(booking_id),
            booked_at=datetime.now(timezone.utc),
        )
        self.db.add(booking)
        try:
            self.db.commit()
            self.db.refresh(booking)
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError(
                "Unexpected error occurred while registering for event"
            ) from error
        return booking
