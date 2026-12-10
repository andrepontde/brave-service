from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from brave_service.database.connection import Base
from brave_service.database.models import Booking, Event
from brave_service.services.eventbrite_webhook import EventbriteWebhookService

EVENTBRITE_EVENT_ID = "123456789"
ATTENDEE_WEBHOOK = {
    "config": {"action": "attendee.updated"},
    "api_url": (
        "https://www.eventbriteapi.com/v3/events/"
        f"{EVENTBRITE_EVENT_ID}/attendees/987654321/"
    ),
}
ORDER_WEBHOOK = {
    "config": {"action": "order.placed"},
    "api_url": "https://www.eventbriteapi.com/v3/orders/456789123/",
}


@pytest.fixture
def engine():
    test_engine = create_engine("sqlite://")
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


def test_attendee_webhook_saves_and_deduplicates_booking(
    engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    eventbrite_attendee = {
        "id": "987654321",
        "event_id": EVENTBRITE_EVENT_ID,
        "order_id": "456789123",
        "status": "Attending",
        "created": "2026-10-01T10:00:00Z",
        "profile": {
            "first_name": "Avery",
            "last_name": "Attendee",
            "email": "avery@example.com",
            "cell_phone": "555-0100",
        },
    }

    def fetch_attendee(resource_url: str, action: str):
        assert resource_url == ATTENDEE_WEBHOOK["api_url"]
        assert action == "attendee.updated"
        return eventbrite_attendee, None

    monkeypatch.setattr(
        EventbriteWebhookService,
        "_fetch_eventbrite_resource",
        staticmethod(fetch_attendee),
    )

    with Session(engine) as db:
        event = Event(
            eventbrite_id=EVENTBRITE_EVENT_ID,
            name="Paid community event",
            starts_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        service = EventbriteWebhookService(db)
        assert service.handle(ATTENDEE_WEBHOOK) == 1
        assert service.handle(ATTENDEE_WEBHOOK) == 1

        bookings = db.scalars(select(Booking)).all()
        assert len(bookings) == 1
        assert bookings[0].event_id == event.id
        assert bookings[0].eventbrite_id == "987654321"
        assert bookings[0].booking_reference == "456789123"
        assert bookings[0].attendee_name == "Avery Attendee"
        assert bookings[0].attendee_email == "avery@example.com"
        assert bookings[0].attendee_phone == "555-0100"
        assert bookings[0].status == "attending"
        assert bookings[0].eventbrite_metadata["action"] == "attendee.updated"


def test_unpaid_attendee_is_saved_with_eventbrite_status(
    engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unpaid_attendee = {
        "id": "987654321",
        "event_id": EVENTBRITE_EVENT_ID,
        "status": "Unpaid",
        "profile": {
            "first_name": "Avery",
            "last_name": "Attendee",
            "email": "avery@example.com",
        },
    }

    def fetch_unpaid_attendee(resource_url: str, action: str):
        assert resource_url == ATTENDEE_WEBHOOK["api_url"]
        assert action == "attendee.updated"
        return unpaid_attendee, None

    monkeypatch.setattr(
        EventbriteWebhookService,
        "_fetch_eventbrite_resource",
        staticmethod(fetch_unpaid_attendee),
    )

    with Session(engine) as db:
        event = Event(
            eventbrite_id=EVENTBRITE_EVENT_ID,
            name="Paid community event",
            starts_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
        )
        db.add(event)
        db.commit()

        assert EventbriteWebhookService(db).handle(ATTENDEE_WEBHOOK) == 1
        bookings = db.scalars(select(Booking)).all()
        assert len(bookings) == 1
        assert bookings[0].eventbrite_id == "987654321"
        assert bookings[0].status == "unpaid"


def test_order_placed_webhook_explains_attendee_action_is_required(
    db_session,
) -> None:
    with pytest.raises(ValueError, match="configure an attendee.updated webhook"):
        EventbriteWebhookService(db_session).handle(ORDER_WEBHOOK)


def test_webhook_rejects_non_eventbrite_api_urls() -> None:
    with pytest.raises(ValueError, match="Invalid Eventbrite API URL"):
        EventbriteWebhookService._fetch_eventbrite_resource(
            "https://example.com/v3/events/1/attendees/2/",
            "attendee.updated",
        )


def test_webhook_requires_eventbrite_private_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("EVENTBRITE_PRIVATE_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="token is not configured"):
        EventbriteWebhookService._fetch_eventbrite_resource(
            ATTENDEE_WEBHOOK["api_url"],
            "attendee.updated",
        )


def test_webhook_fetches_from_eventbrite_with_private_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from io import BytesIO

    import brave_service.services.eventbrite_webhook as webhook_module

    monkeypatch.setenv("EVENTBRITE_PRIVATE_TOKEN", "private-token")
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return BytesIO(
            b'{"id":"987654321","profile":{"email":"avery@example.com"}}'
        )

    monkeypatch.setattr(webhook_module, "urlopen", fake_urlopen)

    resource, event_id = EventbriteWebhookService._fetch_eventbrite_resource(
        ATTENDEE_WEBHOOK["api_url"],
        "attendee.updated",
    )

    assert resource["id"] == "987654321"
    assert event_id == EVENTBRITE_EVENT_ID
    assert requests[0][0].get_header("Authorization") == "Bearer private-token"
    assert requests[0][1] == 10
