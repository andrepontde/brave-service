import asyncio
from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import httpx

from brave_service.database.connection import get_db
from brave_service.database.models import Event
from brave_service.main import app

EVENT_ID = UUID("b1b8c5a5-07fc-4ccb-99e2-a7c93409e8a7")


async def send_public_events_request(db_session: Mock) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)

    def override_get_db() -> Mock:
        return db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.get("/api/v1/events")
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_public_event_list_only_returns_published_event_fields(
    db_session: Mock,
) -> None:
    db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
        Event(
            id=EVENT_ID,
            eventbrite_id="private-event-id",
            eventbrite_url="https://www.eventbrite.com/e/community-event-123",
            name="Community meetup",
            description="An evening event",
            starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            ends_at=datetime(2026, 10, 1, 20, 0, tzinfo=timezone.utc),
            venue="Main hall",
            status="published",
            eventbrite_metadata={"private": "metadata"},
        )
    ]

    response = asyncio.run(send_public_events_request(db_session))

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": str(EVENT_ID),
            "eventbrite_url": "https://www.eventbrite.com/e/community-event-123",
            "name": "Community meetup",
            "description": "An evening event",
            "starts_at": "2026-10-01T18:00:00Z",
            "ends_at": "2026-10-01T20:00:00Z",
            "venue": "Main hall",
            "status": "published",
        }
    ]
    db_session.query.return_value.filter.assert_called_once()


def test_public_event_list_reports_database_errors(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.order_by.return_value.all.side_effect = OSError(
        "database unavailable"
    )

    response = asyncio.run(send_public_events_request(db_session))

    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to list public events"
