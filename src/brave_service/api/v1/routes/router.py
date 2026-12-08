from fastapi import APIRouter

from .admin_router import admin_router
from .booking_admin_router import booking_admin_router
from .auth_router import auth_router
from .info_post_router import info_post_router
from .registration_router import registration_router

v1_router = APIRouter()
v1_router.include_router(admin_router)
v1_router.include_router(booking_admin_router)
v1_router.include_router(info_post_router)
v1_router.include_router(registration_router)
v1_router.include_router(auth_router)
