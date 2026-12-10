import hmac
import os
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from brave_service.database.connection import get_db
from brave_service.services.eventbrite_webhook import EventbriteWebhookService

eventbrite_webhook_router = APIRouter(
    prefix="/webhooks",
    tags=["webhooks"],
)


@eventbrite_webhook_router.post("/eventbrite/{webhook_secret}")
def receive_eventbrite_webhook(
    webhook_secret: str,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
) -> dict[str, int | bool]:
    configured_secret = os.getenv("EVENTBRITE_WEBHOOK_SECRET")
    if not configured_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Eventbrite webhook is not configured",
        )
    if not hmac.compare_digest(webhook_secret, configured_secret):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook secret",
        )

    try:
        processed = EventbriteWebhookService(db).handle(payload)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except LookupError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not process Eventbrite webhook",
        ) from error

    return {"received": True, "processed_attendees": processed}
