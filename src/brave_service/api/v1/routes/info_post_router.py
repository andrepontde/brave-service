from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from brave_service.api.v1.dependencies import get_current_admin
from brave_service.api.v1.schemas.info_post import (
    InfoPostCreate,
    InfoPostResponse,
    InfoPostUpdate,
)
from brave_service.database.connection import get_db
from brave_service.database.models import Admin
from brave_service.services.info_post import (
    CreateInfoPostCommand,
    InfoPostService,
    UpdateInfoPostCommand,
)

info_post_router = APIRouter(
    prefix="/admin/info-posts",
    tags=["admin"],
)


def _info_post_not_found(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=detail,
    )


@info_post_router.post(
    "",
    response_model=InfoPostResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_info_post(
    new_post: InfoPostCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> InfoPostResponse:
    command = CreateInfoPostCommand(**new_post.model_dump())
    try:
        return InfoPostResponse.model_validate(
            InfoPostService(db).create_info_post(command)
        )
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@info_post_router.get(
    "",
    response_model=list[InfoPostResponse],
)
def list_info_posts(
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> list[InfoPostResponse]:
    try:
        return [
            InfoPostResponse.model_validate(post)
            for post in InfoPostService(db).list_info_posts()
        ]
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@info_post_router.get(
    "/{post_id}",
    response_model=InfoPostResponse,
)
def get_info_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> InfoPostResponse:
    try:
        post = InfoPostService(db).get_info_post(post_id)
        return InfoPostResponse.model_validate(post)
    except ValueError as error:
        raise _info_post_not_found(str(error)) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@info_post_router.put(
    "/{post_id}",
    response_model=InfoPostResponse,
)
def update_info_post(
    post_id: UUID,
    update_post: InfoPostUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> InfoPostResponse:
    command = UpdateInfoPostCommand(**update_post.model_dump())
    try:
        post = InfoPostService(db).update_info_post(post_id, command)
        return InfoPostResponse.model_validate(post)
    except ValueError as error:
        raise _info_post_not_found(str(error)) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error


@info_post_router.delete(
    "/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_info_post(
    post_id: UUID,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
) -> None:
    try:
        InfoPostService(db).delete_info_post(post_id)
    except ValueError as error:
        raise _info_post_not_found(str(error)) from error
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
