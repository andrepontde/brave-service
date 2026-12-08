import asyncio
from datetime import datetime, timezone
from typing import Any
from unittest.mock import Mock
from uuid import UUID

import httpx

from brave_service.api.v1.dependencies import get_current_admin
from brave_service.database.connection import get_db
from brave_service.database.models import Admin, Booking, Event
from brave_service.main import app

ADMIN_ID = UUID("6ab2ad01-357c-4c0e-b3df-c340da7c0e98")
BOOKING_ID = UUID("ab2a4540-f0e0-4d12-96aa-450121f82f21")
EVENT_ID = UUID("b1b8c5a5-07fc-4ccb-99e2-a7c93409e8a7")
BOOKING_PAYLOAD = {
    "event_id": str(EVENT_ID),
    "attendee_name": "Test attendee",
    "attendee_email": "attendee@example.com",
    "attendee_phone": "555-0100",
}


async def send_booking_request(
    db_session: Mock,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    authenticated: bool = True,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)

    def override_get_db() -> Mock:
        return db_session

    app.dependency_overrides[get_db] = override_get_db
    if authenticated:
        app.dependency_overrides[get_current_admin] = lambda: Admin(
            id=ADMIN_ID,
            email="admin@example.com",
            password_hash="unused",
        )

    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            if payload is None:
                return await client.request(method, path)
            return await client.request(method, path, json=payload)
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_admin, None)


def test_admin_booking_routes_require_authentication(db_session: Mock) -> None:
    response = asyncio.run(
        send_booking_request(
            db_session,
            "GET",
            "/api/v1/admin/bookings",
            authenticated=False,
        )
    )

    assert response.status_code == 401


def test_admin_can_create_booking(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = Event(
        id=EVENT_ID,
        name="Community meetup",
        starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
    )
    response = asyncio.run(
        send_booking_request(
            db_session,
            "POST",
            "/api/v1/admin/bookings",
            BOOKING_PAYLOAD,
        )
    )

    assert response.status_code == 201
    assert response.json()["event_id"] == str(EVENT_ID)
    assert response.json()["eventbrite_id"] is None
    assert response.json()["status"] == "pending"
    db_session.add.assert_called_once()


def test_admin_can_choose_booking_status_on_creation(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = Event(
        id=EVENT_ID,
        name="Community meetup",
        starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
    )
    payload = {**BOOKING_PAYLOAD, "status": "confirmed"}

    response = asyncio.run(
        send_booking_request(
            db_session,
            "POST",
            "/api/v1/admin/bookings",
            payload,
        )
    )

    assert response.status_code == 201
    assert response.json()["status"] == "confirmed"


def test_admin_can_list_bookings(db_session: Mock) -> None:
    db_session.query.return_value.order_by.return_value.all.return_value = [
        Booking(
            id=BOOKING_ID,
            event_id=EVENT_ID,
            eventbrite_id=None,
            attendee_name="Test attendee",
            attendee_email="attendee@example.com",
            attendee_phone=None,
            status="pending",
            booking_reference=str(BOOKING_ID),
            booked_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            eventbrite_metadata=None,
        )
    ]

    response = asyncio.run(
        send_booking_request(db_session, "GET", "/api/v1/admin/bookings")
    )

    assert response.status_code == 200
    assert response.json()[0]["id"] == str(BOOKING_ID)


def test_admin_can_get_booking(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = (
        Booking(
            id=BOOKING_ID,
            event_id=EVENT_ID,
            eventbrite_id=None,
            attendee_name="Test attendee",
            attendee_email="attendee@example.com",
            attendee_phone=None,
            status="pending",
            booking_reference=str(BOOKING_ID),
            booked_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            eventbrite_metadata=None,
        )
    )

    response = asyncio.run(
        send_booking_request(
            db_session,
            "GET",
            f"/api/v1/admin/bookings/{BOOKING_ID}",
        )
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(BOOKING_ID)


def test_admin_can_update_booking(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = (
        Booking(
            id=BOOKING_ID,
            event_id=EVENT_ID,
            eventbrite_id=None,
            attendee_name="Test attendee",
            attendee_email="attendee@example.com",
            attendee_phone=None,
            status="pending",
            booking_reference=str(BOOKING_ID),
            booked_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
            eventbrite_metadata=None,
        )
    )

    response = asyncio.run(
        send_booking_request(
            db_session,
            "PUT",
            f"/api/v1/admin/bookings/{BOOKING_ID}",
            {"status": "confirmed"},
        )
    )

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    db_session.commit.assert_called_once_with()


def test_admin_can_delete_booking(db_session: Mock) -> None:
    booking = Booking(
        id=BOOKING_ID,
        event_id=EVENT_ID,
        eventbrite_id=None,
        attendee_name="Test attendee",
        attendee_email="attendee@example.com",
        attendee_phone=None,
        status="pending",
        booking_reference=str(BOOKING_ID),
        booked_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
        eventbrite_metadata=None,
    )
    db_session.query.return_value.filter.return_value.first.return_value = booking

    response = asyncio.run(
        send_booking_request(
            db_session,
            "DELETE",
            f"/api/v1/admin/bookings/{BOOKING_ID}",
        )
    )

    assert response.status_code == 204
    db_session.delete.assert_called_once_with(booking)
    db_session.commit.assert_called_once_with()
