import asyncio
from typing import Any
from unittest.mock import Mock

import httpx

from brave_service.database.connection import get_db
from brave_service.main import app
from brave_service.services.eventbrite_webhook import EventbriteWebhookService


async def send_webhook(
    db_session: Mock,
    secret: str,
    payload: dict[str, Any],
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
                f"/api/v1/webhooks/eventbrite/{secret}",
                json=payload,
            )
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_eventbrite_webhook_rejects_wrong_secret(
    db_session: Mock,
    monkeypatch,
) -> None:
    monkeypatch.setenv("EVENTBRITE_WEBHOOK_SECRET", "configured-secret")

    response = asyncio.run(
        send_webhook(
            db_session,
            "incorrect-secret",
            {"config": {"action": "attendee.updated"}},
        )
    )

    assert response.status_code == 403
    db_session.query.assert_not_called()


def test_eventbrite_webhook_accepts_configured_secret(
    db_session: Mock,
    monkeypatch,
) -> None:
    monkeypatch.setenv("EVENTBRITE_WEBHOOK_SECRET", "configured-secret")
    monkeypatch.setattr(
        EventbriteWebhookService,
        "handle",
        staticmethod(lambda payload: len(payload)),
    )

    response = asyncio.run(
        send_webhook(
            db_session,
            "configured-secret",
            {"config": {"action": "attendee.updated"}},
        )
    )

    assert response.status_code == 200
    assert response.json() == {"received": True, "processed_attendees": 1}
