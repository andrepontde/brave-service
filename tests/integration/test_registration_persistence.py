from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from brave_service.database.models import Booking, Event


def test_public_event_registration_is_persisted(
    database_engine,
    api_request,
) -> None:
    with Session(database_engine) as db:
        published_event = Event(
            name="Community meetup",
            starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            status="published",
        )
        db.add_all(
            [
                published_event,
                Event(
                    name="Draft meetup",
                    starts_at=datetime(2026, 10, 2, 18, 0, tzinfo=timezone.utc),
                    status="draft",
                ),
            ]
        )
        db.commit()
        db.refresh(published_event)
        event_id = published_event.id

    public_events = api_request("GET", "/api/v1/events")

    assert public_events.status_code == 200
    assert [event["name"] for event in public_events.json()] == [
        "Community meetup"
    ]

    registration = api_request(
        "POST",
        f"/api/v1/events/{event_id}/registrations",
        payload={
            "attendee_name": "Test attendee",
            "attendee_email": "attendee@example.com",
        },
    )

    assert registration.status_code == 201
    assert registration.json()["event_id"] == str(event_id)
    assert registration.json()["booking_reference"]

    with Session(database_engine) as db:
        booking = db.scalar(
            select(Booking).where(Booking.event_id == UUID(str(event_id)))
        )

    assert booking is not None
    assert booking.attendee_name == "Test attendee"
    assert booking.attendee_email == "attendee@example.com"
    assert booking.status == "pending"
