from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, TypeAdapter
from pydantic import ValidationError, field_validator

_HTTP_URL_ADAPTER = TypeAdapter(AnyHttpUrl)


def _validate_eventbrite_url(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        parsed_url = _HTTP_URL_ADAPTER.validate_python(value)
    except ValidationError as error:
        raise ValueError("Eventbrite URL must be a valid HTTPS URL") from error
    if parsed_url.scheme != "https":
        raise ValueError("Eventbrite URL must use HTTPS")
    return str(parsed_url)


class EventCreate(BaseModel):
    eventbrite_id: str | None = Field(default=None, min_length=1, max_length=255)
    eventbrite_url: str | None = Field(default=None, max_length=2048)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    venue: str | None = Field(default=None, max_length=255)
    status: str = Field(default="published", min_length=1, max_length=50)
    eventbrite_metadata: dict[str, Any] | None = None

    @field_validator("eventbrite_url")
    @classmethod
    def validate_eventbrite_url(cls, value: str | None) -> str | None:
        return _validate_eventbrite_url(value)


class EventUpdate(BaseModel):
    eventbrite_url: str | None = Field(default=None, max_length=2048)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    venue: str | None = Field(default=None, max_length=255)
    status: str | None = Field(default=None, min_length=1, max_length=50)
    eventbrite_metadata: dict[str, Any] | None = None

    @field_validator("eventbrite_url")
    @classmethod
    def validate_eventbrite_url(cls, value: str | None) -> str | None:
        return _validate_eventbrite_url(value)


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    eventbrite_id: str | None
    eventbrite_url: str | None
    name: str
    description: str | None
    starts_at: datetime
    ends_at: datetime | None
    venue: str | None
    status: str
    eventbrite_metadata: dict[str, Any] | None


class PublicEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    eventbrite_url: str | None
    name: str
    description: str | None
    starts_at: datetime
    ends_at: datetime | None
    venue: str | None
    status: str