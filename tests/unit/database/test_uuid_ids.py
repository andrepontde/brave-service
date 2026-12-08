from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from brave_service.database.connection import Base
from brave_service.database.models import Admin, Booking, Event, InfoPost


def test_all_models_generate_uuid_ids_and_booking_uses_uuid_event_id() -> None:
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            event = Event(
                name="Community meetup",
                starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            )
            booking = Booking(
                event=event,
                eventbrite_id="booking-123",
                attendee_name="Test attendee",
                attendee_email="attendee@example.com",
                status="pending",
                booking_reference="reference-123",
                booked_at=datetime(2026, 9, 1, 12, 0, tzinfo=timezone.utc),
            )
            admin = Admin(email="admin@example.com", password_hash="unused")
            post = InfoPost(title="Visa renewal", content="Visit the local office.")
            db.add_all([admin, event, booking, post])
            db.commit()

            assert isinstance(admin.id, UUID)
            assert isinstance(event.id, UUID)
            assert isinstance(booking.id, UUID)
            assert isinstance(booking.event_id, UUID)
            assert booking.event_id == event.id
            assert isinstance(post.id, UUID)
    finally:
        engine.dispose()
