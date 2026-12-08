from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from brave_service.api.v1.schemas.booking import (
    EventRegistrationCreate,
    EventRegistrationResponse,
)
from brave_service.database.connection import get_db
from brave_service.services.registration import (
    EventbriteCheckoutRequiredError,
    EventRegistrationCommand,
    EventRegistrationService,
)

registration_router = APIRouter(
    prefix="/events",
    tags=["registrations"],
)


@registration_router.post(
    "/{event_id}/registrations",
    response_model=EventRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_for_event(
    event_id: UUID,
    registration: EventRegistrationCreate,
    db: Session = Depends(get_db),
) -> EventRegistrationResponse:
    command = EventRegistrationCommand(
        event_id=event_id,
        attendee_name=registration.attendee_name,
        attendee_email=registration.attendee_email,
        attendee_phone=registration.attendee_phone,
    )
    try:
        booking = EventRegistrationService(db).register(command)
        return EventRegistrationResponse.model_validate(booking)
    except EventbriteCheckoutRequiredError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
