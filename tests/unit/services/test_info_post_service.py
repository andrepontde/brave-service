from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from brave_service.database.models import InfoPost
from brave_service.services.info_post import (
    CreateInfoPostCommand,
    InfoPostService,
    UpdateInfoPostCommand,
)

POST_ID = UUID("c013c8c0-6a1a-4f3d-bbf2-d9c5d3776752")


def test_create_info_post_adds_commits_and_refreshes(db_session: Mock) -> None:
    command = CreateInfoPostCommand(
        title="Visa renewal",
        content="Visit the local office.",
    )

    result = InfoPostService(db_session).create_info_post(command)

    assert isinstance(result, InfoPost)
    assert result.title == "Visa renewal"
    db_session.add.assert_called_once_with(result)
    db_session.commit.assert_called_once_with()
    db_session.refresh.assert_called_once_with(result)


def test_create_info_post_generates_uuid_id() -> None:
    engine = create_engine("sqlite://")
    try:
        InfoPost.__table__.create(engine)
        with Session(engine) as db_session:
            result = InfoPostService(db_session).create_info_post(
                CreateInfoPostCommand(title="Visa renewal", content="Details")
            )

            assert isinstance(result.id, UUID)
    finally:
        engine.dispose()


def test_create_info_post_rolls_back_on_database_error(db_session: Mock) -> None:
    db_session.commit.side_effect = OSError("database unavailable")

    with pytest.raises(RuntimeError, match="creating info post"):
        InfoPostService(db_session).create_info_post(
            CreateInfoPostCommand(title="Visa renewal", content="Details")
        )

    db_session.rollback.assert_called_once_with()
    db_session.refresh.assert_not_called()


def test_list_info_posts_orders_by_id(db_session: Mock) -> None:
    posts = [InfoPost(id=POST_ID, title="First", content="One")]
    db_session.query.return_value.order_by.return_value.all.return_value = posts

    result = InfoPostService(db_session).list_info_posts()

    assert result == posts
    db_session.query.return_value.order_by.assert_called_once_with(InfoPost.id)


def test_get_info_post_returns_not_found(db_session: Mock) -> None:
    db_session.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(ValueError, match="Info post not found"):
        InfoPostService(db_session).get_info_post(POST_ID)


def test_update_info_post_changes_only_supplied_fields(db_session: Mock) -> None:
    post = InfoPost(id=POST_ID, title="Old title", content="Existing details")
    db_session.query.return_value.filter.return_value.first.return_value = post

    result = InfoPostService(db_session).update_info_post(
        POST_ID,
        UpdateInfoPostCommand(title=None, content="Updated details"),
    )

    assert result.title == "Old title"
    assert result.content == "Updated details"
    db_session.commit.assert_called_once_with()
    db_session.refresh.assert_called_once_with(post)


def test_update_info_post_with_no_fields_skips_commit(db_session: Mock) -> None:
    post = InfoPost(id=POST_ID, title="Title", content="Details")
    db_session.query.return_value.filter.return_value.first.return_value = post

    result = InfoPostService(db_session).update_info_post(
        POST_ID,
        UpdateInfoPostCommand(title=None, content=None),
    )

    assert result is post
    db_session.commit.assert_not_called()


def test_delete_info_post_deletes_and_commits(db_session: Mock) -> None:
    post = InfoPost(id=POST_ID, title="Title", content="Details")
    db_session.query.return_value.filter.return_value.first.return_value = post

    InfoPostService(db_session).delete_info_post(POST_ID)

    db_session.delete.assert_called_once_with(post)
    db_session.commit.assert_called_once_with()
