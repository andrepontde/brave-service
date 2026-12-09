from fastapi import APIRouter

from .booking_admin_router import booking_admin_router
from .auth_router import auth_router
from .eventbrite_webhook_router import eventbrite_webhook_router
from .event_router import event_router
from .info_post_router import info_post_router
from .public_event_router import public_event_router
from .public_info_post_router import public_info_post_router
from .registration_router import registration_router

v1_router = APIRouter()
v1_router.include_router(event_router)
v1_router.include_router(public_event_router)
v1_router.include_router(public_info_post_router)
v1_router.include_router(booking_admin_router)
v1_router.include_router(info_post_router)
v1_router.include_router(registration_router)
v1_router.include_router(eventbrite_webhook_router)
v1_router.include_router(auth_router)
