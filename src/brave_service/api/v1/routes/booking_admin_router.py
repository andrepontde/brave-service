from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from brave_service.api.v1.dependencies import get_current_admin
from brave_service.api.v1.schemas.booking import (
    AdminBookingCreate,
    BookingResponse,
    BookingUpdate,
)
from brave_service.database.connection import get_db
from brave_service.database.models import Admin
from brave_service.services.admin.booking_models import UpdateBookingCommand
from brave_service.services.admin.booking_service import AdminBookingService
from brave_service.services.registration import EventRegistrationCommand

booking_admin_router = APIRouter(
    prefix="/admin/bookings",
    tags=["admin"],
)


def _not_found(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=detail,
    )


@booking_admin_router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_booking(
    new_booking: AdminBookingCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> BookingResponse:
    command = EventRegistrationCommand(
        event_id=new_booking.event_id,
        attendee_name=new_booking.attendee_name,
        attendee_email=str(new_booking.attendee_email),
        attendee_phone=new_booking.attendee_phone,
        status=new_booking.status,
    )
    try:
        booking = AdminBookingService(db).create_booking(command)
        return BookingResponse.model_validate(booking)
    except ValueError as error:
        raise _not_found(str(error)) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@booking_admin_router.get(
    "",
    response_model=list[BookingResponse],
)
def list_bookings(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> list[BookingResponse]:
    try:
        return [
            BookingResponse.model_validate(booking)
            for booking in AdminBookingService(db).list_bookings()
        ]
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@booking_admin_router.get(
    "/{booking_id}",
    response_model=BookingResponse,
)
def get_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> BookingResponse:
    try:
        booking = AdminBookingService(db).get_booking(booking_id)
        return BookingResponse.model_validate(booking)
    except LookupError as error:
        raise _not_found(str(error)) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@booking_admin_router.put(
    "/{booking_id}",
    response_model=BookingResponse,
)
def update_booking(
    booking_id: UUID,
    update: BookingUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> BookingResponse:
    try:
        booking = AdminBookingService(db).update_booking(
            booking_id,
            UpdateBookingCommand(
                changes=update.model_dump(exclude_unset=True),
            ),
        )
        return BookingResponse.model_validate(booking)
    except LookupError as error:
        raise _not_found(str(error)) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@booking_admin_router.delete(
    "/{booking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> None:
    try:
        AdminBookingService(db).delete_booking(booking_id)
    except LookupError as error:
        raise _not_found(str(error)) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
