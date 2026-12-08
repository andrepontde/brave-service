from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from brave_service.database.models import Booking, Event
from brave_service.services.registration import (
    EventRegistrationCommand,
    EventRegistrationService,
)

from .booking_models import UpdateBookingCommand


class AdminBookingService:
    _UPDATE_FIELDS = {
        "event_id",
        "attendee_name",
        "attendee_email",
        "attendee_phone",
        "status",
        "booking_reference",
        "eventbrite_metadata",
    }
    _REQUIRED_FIELDS = {
        "event_id",
        "attendee_name",
        "attendee_email",
        "status",
        "booking_reference",
    }

    def __init__(self, db: Session):
        self.db = db

    def create_booking(self, command: EventRegistrationCommand) -> Booking:
        return EventRegistrationService(self.db).register(command)

    def list_bookings(self) -> list[Booking]:
        try:
            return self.db.query(Booking).order_by(Booking.booked_at.desc()).all()
        except (OSError, SQLAlchemyError) as error:
            raise RuntimeError(
                "Unexpected error occurred while listing bookings"
            ) from error

    def get_booking(self, booking_id: UUID) -> Booking:
        try:
            booking = (
                self.db.query(Booking)
                .filter(Booking.id == booking_id)
                .first()
            )
        except (OSError, SQLAlchemyError) as error:
            raise RuntimeError(
                "Unexpected error occurred while getting booking"
            ) from error
        if booking is None:
            raise LookupError("Booking not found")
        return booking

    def update_booking(
        self,
        booking_id: UUID,
        command: UpdateBookingCommand,
    ) -> Booking:
        booking = self.get_booking(booking_id)
        if not command.changes:
            return booking
        if not command.changes.keys() <= self._UPDATE_FIELDS:
            raise ValueError("Unsupported booking update field")
        if any(
            field in self._REQUIRED_FIELDS and value is None
            for field, value in command.changes.items()
        ):
            raise ValueError("Required booking fields cannot be null")

        event_id = command.changes.get("event_id")
        if event_id is not None:
            if not isinstance(event_id, UUID):
                raise ValueError("Invalid event ID")
            try:
                event = self.db.query(Event).filter(Event.id == event_id).first()
            except (OSError, SQLAlchemyError) as error:
                raise RuntimeError(
                    "Unexpected error occurred while checking event"
                ) from error
            if event is None:
                raise LookupError("Event not found")

        for field, value in command.changes.items():
            setattr(booking, field, value)

        try:
            self.db.commit()
            self.db.refresh(booking)
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError(
                "Unexpected error occurred while updating booking"
            ) from error
        return booking

    def delete_booking(self, booking_id: UUID) -> None:
        booking = self.get_booking(booking_id)
        self.db.delete(booking)
        try:
            self.db.commit()
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError(
                "Unexpected error occurred while deleting booking"
            ) from error
