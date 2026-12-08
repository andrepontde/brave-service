import json
import os
import re
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from brave_service.database.models import Booking, Event


_ORDER_PATH = re.compile(r"/v3/orders/([0-9]+)/?")
_ATTENDEE_PATH = re.compile(r"/v3/events/([0-9]+)/attendees/([0-9]+)/?")


class EventbriteWebhookService:
    def __init__(self, db: Session):
        self.db = db

    def handle(self, payload: dict[str, Any]) -> int:
        config = payload.get("config")
        action = config.get("action") if isinstance(config, dict) else None
        if action not in {"attendee.updated", "order.placed"}:
            return 0

        resource_url = payload.get("api_url")
        if not isinstance(resource_url, str):
            raise ValueError("Webhook is missing its Eventbrite API URL")

        resource, eventbrite_event_id = self._fetch_eventbrite_resource(
            resource_url,
            action,
        )
        attendees = self._attendees(resource)
        if not attendees:
            raise ValueError("Eventbrite API response contained no attendees")

        eventbrite_event_id = (
            eventbrite_event_id
            or self._event_id(resource)
            or self._event_id(payload)
        )
        if eventbrite_event_id is None:
            raise ValueError("Webhook does not identify an Eventbrite event")

        try:
            event = (
                self.db.query(Event)
                .filter(Event.eventbrite_id == eventbrite_event_id)
                .first()
            )
        except (OSError, SQLAlchemyError) as error:
            raise RuntimeError("Could not look up the Eventbrite event") from error

        if event is None:
            raise LookupError("No local event is linked to this Eventbrite event")

        order_id = resource.get("id") if action == "order.placed" else None
        order_id = str(order_id) if order_id is not None else None
        created_or_updated = 0

        try:
            for attendee in attendees:
                status = attendee.get("status")
                if not isinstance(status, str):
                    status = "attending" if action == "order.placed" else None
                status = status.lower() if status else None

                attendee_id = attendee.get("id")
                if attendee_id is None:
                    raise ValueError("Eventbrite attendee is missing its ID")
                attendee_id = str(attendee_id)

                booking = (
                    self.db.query(Booking)
                    .filter(Booking.eventbrite_id == attendee_id)
                    .first()
                )
                if booking is None and status not in {"attending", "attended"}:
                    continue
                if booking is not None and booking.event_id != event.id:
                    raise ValueError(
                        "Eventbrite attendee is already linked to another event"
                    )

                profile = attendee.get("profile")
                profile = profile if isinstance(profile, dict) else {}
                email = profile.get("email") or attendee.get("email")
                first_name = profile.get("first_name") or attendee.get("first_name")
                last_name = profile.get("last_name") or attendee.get("last_name")
                name = profile.get("name") or attendee.get("name")
                if not name:
                    name = " ".join(
                        part for part in (first_name, last_name) if part
                    )
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("Eventbrite attendee is missing a name")
                if not isinstance(email, str) or not email.strip():
                    raise ValueError("Eventbrite attendee is missing an email")
                if status is None:
                    raise ValueError("Eventbrite attendee is missing its status")

                attendee_order_id = attendee.get("order_id")
                booking_reference = str(attendee_order_id or order_id or attendee_id)
                booked_at = self._parse_datetime(
                    attendee.get("created") or resource.get("created")
                )
                metadata = {
                    "action": action,
                    "resource": resource,
                    "attendee": attendee,
                }

                if booking is None:
                    booking = Booking(
                        event_id=event.id,
                        eventbrite_id=attendee_id,
                        attendee_name=name.strip(),
                        attendee_email=email.strip(),
                        attendee_phone=(
                            profile.get("cell_phone")
                            or profile.get("phone")
                            or attendee.get("phone")
                        ),
                        status=status,
                        booking_reference=booking_reference,
                        booked_at=booked_at,
                        eventbrite_metadata=metadata,
                    )
                    self.db.add(booking)
                else:
                    booking.attendee_name = name.strip()
                    booking.attendee_email = email.strip()
                    booking.attendee_phone = (
                        profile.get("cell_phone")
                        or profile.get("phone")
                        or attendee.get("phone")
                    )
                    booking.status = status
                    booking.booking_reference = booking_reference
                    booking.eventbrite_metadata = metadata
                created_or_updated += 1

            self.db.commit()
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError("Could not save Eventbrite attendees") from error
        except ValueError:
            self.db.rollback()
            raise

        return created_or_updated

    @staticmethod
    def _fetch_eventbrite_resource(
        resource_url: str,
        action: str,
    ) -> tuple[dict[str, Any], str | None]:
        parsed_url = urlsplit(resource_url)
        if (
            parsed_url.scheme != "https"
            or parsed_url.netloc != "www.eventbriteapi.com"
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise ValueError("Invalid Eventbrite API URL")

        eventbrite_event_id: str | None = None
        if action == "order.placed":
            match = _ORDER_PATH.fullmatch(parsed_url.path)
            if match is None:
                raise ValueError("Order webhook must reference an Eventbrite order")
        else:
            match = _ATTENDEE_PATH.fullmatch(parsed_url.path)
            if match is None:
                raise ValueError(
                    "Attendee webhook must reference an Eventbrite attendee"
                )
            eventbrite_event_id = match.group(1)

        token = os.getenv("EVENTBRITE_PRIVATE_TOKEN")
        if not token:
            raise RuntimeError("Eventbrite API token is not configured")

        request = Request(
            resource_url,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {token}",
            },
        )
        try:
            with urlopen(request, timeout=10) as response:
                resource = json.load(response)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
            raise RuntimeError("Could not retrieve data from Eventbrite") from error

        if not isinstance(resource, dict):
            raise ValueError("Eventbrite returned an invalid resource")
        nested_attendee = resource.get("attendee")
        if isinstance(nested_attendee, dict):
            resource = nested_attendee
        return resource, eventbrite_event_id

    @staticmethod
    def _attendees(resource: dict[str, Any]) -> list[dict[str, Any]]:
        attendee_list = resource.get("attendees")
        if isinstance(attendee_list, list):
            return [item for item in attendee_list if isinstance(item, dict)]
        if isinstance(resource.get("id"), (str, int)) and isinstance(
            resource.get("profile"), dict
        ):
            return [resource]
        return []

    @staticmethod
    def _event_id(resource: dict[str, Any]) -> str | None:
        event_id = resource.get("event_id")
        event = resource.get("event")
        if event_id is None and isinstance(event, dict):
            event_id = event.get("id")
        return str(event_id) if event_id is not None else None

    @staticmethod
    def _parse_datetime(value: Any) -> datetime:
        if isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                pass
            else:
                return (
                    parsed.replace(tzinfo=timezone.utc)
                    if parsed.tzinfo is None
                    else parsed
                )
        return datetime.now(timezone.utc)
