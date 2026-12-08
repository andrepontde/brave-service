from fastapi import APIRouter

from .auth_router import auth_router
from .event_router import event_router
from .info_post_router import info_post_router

v1_router = APIRouter()
v1_router.include_router(event_router)
v1_router.include_router(info_post_router)
v1_router.include_router(auth_router)
