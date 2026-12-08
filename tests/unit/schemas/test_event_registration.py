import pytest
from pydantic import ValidationError

from brave_service.api.v1.schemas.booking import EventRegistrationCreate


def test_event_registration_requires_only_attendee_details() -> None:
    registration = EventRegistrationCreate(
        attendee_name="Test attendee",
        attendee_email="attendee@example.com",
    )

    assert registration.attendee_name == "Test attendee"
    assert registration.attendee_email == "attendee@example.com"
    assert registration.attendee_phone is None


@pytest.mark.parametrize(
    "payload",
    [
        {"attendee_name": "", "attendee_email": "attendee@example.com"},
        {"attendee_name": "Test attendee", "attendee_email": "invalid"},
    ],
)
def test_event_registration_rejects_invalid_attendee_details(
    payload: dict[str, str],
) -> None:
    with pytest.raises(ValidationError):
        EventRegistrationCreate(**payload)
