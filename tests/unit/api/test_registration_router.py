import asyncio
from datetime import datetime, timezone
from typing import Any
from unittest.mock import Mock
from uuid import UUID

import httpx

from brave_service.database.connection import get_db
from brave_service.database.models import Event
from brave_service.main import app

EVENT_ID = UUID("b1b8c5a5-07fc-4ccb-99e2-a7c93409e8a7")
REGISTRATION_PAYLOAD = {
    "attendee_name": "Test attendee",
    "attendee_email": "attendee@example.com",
}


async def send_registration_request(
    db_session: Mock,
    event_id: UUID | str = EVENT_ID,
    payload: dict[str, Any] | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)

    def override_get_db() -> Mock:
        return db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.post(
                f"/api/v1/events/{event_id}/registrations",
                json=REGISTRATION_PAYLOAD if payload is None else payload,
            )
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_registration_is_public_and_returns_confirmation(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = Event(
        id=EVENT_ID,
        name="Community meetup",
        starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
    )

    response = asyncio.run(send_registration_request(db_session))

    assert response.status_code == 201
    assert response.json()["event_id"] == str(EVENT_ID)
    assert response.json()["status"] == "pending"
    assert response.json()["booking_reference"]
    assert response.json()["id"] == response.json()["booking_reference"]
    db_session.commit.assert_called_once_with()


def test_registration_returns_not_found_for_unknown_event(
    db_session: Mock,
) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = None

    response = asyncio.run(send_registration_request(db_session))

    assert response.status_code == 404
    assert response.json()["detail"] == "Event not found"


def test_registration_conflicts_when_event_has_eventbrite_url(
    db_session: Mock,
) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = Event(
        id=EVENT_ID,
        name="Paid community event",
        starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
        eventbrite_url="https://www.eventbrite.com/e/paid-community-event-123",
    )

    response = asyncio.run(send_registration_request(db_session))

    assert response.status_code == 409
    assert response.json()["detail"] == "Register for this event through Eventbrite"
    db_session.add.assert_not_called()
    db_session.commit.assert_not_called()


def test_registration_rejects_invalid_event_uuid(db_session: Mock) -> None:
    response = asyncio.run(send_registration_request(db_session, "not-a-uuid"))

    assert response.status_code == 422
