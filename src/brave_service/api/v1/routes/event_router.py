from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from brave_service.api.v1.dependencies import get_current_admin
from brave_service.api.v1.schemas.event import (
    EventCreate,
    EventResponse,
    EventUpdate,
    EventResponse as EventDetailResponse,
)
from brave_service.database.models import Admin
from brave_service.database.connection import get_db
from brave_service.services.admin import AdminService
from brave_service.services.admin.event_models import (
    CreateEventCommand,
    UpdateEventCommand,
    DeleteEventCommand,
)

event_router = APIRouter(
    prefix="/admin",
    tags=["admin"],
)


def _event_detail(event: EventDetailResponse) -> EventDetailResponse:
    """Return the event unchanged; kept so the response model stays explicit."""
    return event


def _event_not_found(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=detail,
    )


@event_router.get(
    "/events",
    response_model=list[EventResponse],
)
def list_events(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> list[EventResponse]:
    try:
        return [
            EventResponse.model_validate(event)
            for event in AdminService(db).list_events()
        ]
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


# Create a new event. Returns the created event.
@event_router.post(
    "/event",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    new_event: EventCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> EventResponse:
    try:
        # unpack the EventCreate model into a CreateEventCommand, then pass it to the AdminService
        command = CreateEventCommand(**new_event.model_dump())
        return AdminService(db).create_event(command)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


# Fetch a single event. Returns the event.
@event_router.get(
    "/event/{event_id}",
    response_model=EventResponse,
)
def get_event(
    event_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> EventResponse:
    try:
        event = AdminService(db).get_event(event_id)
        return EventResponse.model_validate(event)
    except ValueError as error:
        raise _event_not_found(str(error))
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


# Update an event. Partial fields are merged onto the existing row.
# Returns the updated event.
@event_router.put(
    "/event/{event_id}",
    response_model=EventResponse,
    status_code=status.HTTP_200_OK,
)
def update_event(
    event_id: UUID,
    update_event: EventUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> EventResponse:
    try:
        command = UpdateEventCommand(
            name=update_event.name,
            description=update_event.description,
            starts_at=update_event.starts_at,
            ends_at=update_event.ends_at,
            venue=update_event.venue,
            status=update_event.status,
            eventbrite_metadata=update_event.eventbrite_metadata,
            eventbrite_url=update_event.eventbrite_url,
            eventbrite_url_is_set=(
                "eventbrite_url" in update_event.model_fields_set
            ),
        )
        return AdminService(db).update_event(event_id, command)
    except ValueError as error:
        raise _event_not_found(str(error))
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


# Delete an event.
@event_router.delete(
    "/event/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_event(
    event_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> None:
    try:
        AdminService(db).delete_event(event_id)
        return None
    except ValueError as error:
        raise _event_not_found(str(error))
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error