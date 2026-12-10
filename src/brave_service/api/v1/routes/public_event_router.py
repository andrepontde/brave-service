from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from brave_service.api.v1.schemas.event import PublicEventResponse
from brave_service.database.connection import get_db
from brave_service.database.models import Event

public_event_router = APIRouter(
    prefix="/events",
    tags=["events"],
)


@public_event_router.get(
    "",
    response_model=list[PublicEventResponse],
)
def list_public_events(
    db: Session = Depends(get_db),
) -> list[PublicEventResponse]:
    try:
        events = (
            db.query(Event)
            .filter(Event.status == "published")
            .order_by(Event.starts_at)
            .all()
        )
    except (OSError, SQLAlchemyError) as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to list public events",
        ) from error
    return [PublicEventResponse.model_validate(event) for event in events]
