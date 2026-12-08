from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class EventRegistrationCommand:
    event_id: UUID
    attendee_name: str
    attendee_email: str
    attendee_phone: str | None
    status: str = "pending"
