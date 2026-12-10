from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from brave_service.api.v1.schemas.info_post import InfoPostResponse
from brave_service.database.connection import get_db
from brave_service.services.admin import AdminService

public_info_post_router = APIRouter(
    prefix="/info-posts",
    tags=["info board"],
)


@public_info_post_router.get(
    "",
    response_model=list[InfoPostResponse],
)
def list_public_info_posts(
    db: Session = Depends(get_db),
) -> list[InfoPostResponse]:
    try:
        return [
            InfoPostResponse.model_validate(post)
            for post in AdminService(db).list_info_posts()
        ]
    except RuntimeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        ) from error
