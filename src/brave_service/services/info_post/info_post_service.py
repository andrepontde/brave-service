from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from brave_service.database.models import InfoPost

from .commands import CreateInfoPostCommand, UpdateInfoPostCommand


class InfoPostService:
    def __init__(self, db: Session):
        self.db = db

    def create_info_post(self, command: CreateInfoPostCommand) -> InfoPost:
        post = InfoPost(title=command.title, content=command.content)
        self.db.add(post)
        try:
            self.db.commit()
            self.db.refresh(post)
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError(
                "Unexpected error occurred while creating info post"
            ) from error
        return post

    def list_info_posts(self) -> list[InfoPost]:
        try:
            return (
                self.db.query(InfoPost)
                .order_by(InfoPost.id)
                .all()
            )
        except (OSError, SQLAlchemyError) as error:
            raise RuntimeError(
                "Unexpected error occurred while listing info posts"
            ) from error

    def get_info_post(self, post_id: UUID) -> InfoPost:
        try:
            post = self.db.query(InfoPost).filter(InfoPost.id == post_id).first()
        except (OSError, SQLAlchemyError) as error:
            raise RuntimeError(
                "Unexpected error occurred while getting info post"
            ) from error
        if post is None:
            raise ValueError("Info post not found")
        return post

    def update_info_post(
        self,
        post_id: UUID,
        command: UpdateInfoPostCommand,
    ) -> InfoPost:
        post = self.get_info_post(post_id)
        updates = {
            "title": command.title,
            "content": command.content,
        }
        for field, value in updates.items():
            if value is not None:
                setattr(post, field, value)

        if all(value is None for value in updates.values()):
            return post

        try:
            self.db.commit()
            self.db.refresh(post)
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError(
                "Unexpected error occurred while updating info post"
            ) from error
        return post

    def delete_info_post(self, post_id: UUID) -> None:
        post = self.get_info_post(post_id)
        self.db.delete(post)
        try:
            self.db.commit()
        except (OSError, SQLAlchemyError) as error:
            self.db.rollback()
            raise RuntimeError(
                "Unexpected error occurred while deleting info post"
            ) from error
