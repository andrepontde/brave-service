from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import pytest
from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from brave_service.database.connection import Base
from brave_service.database.models import Event, InfoPost
from brave_service.services.admin import AdminService
from brave_service.services.admin import (
	CreateEventCommand,
	CreateInfoPostCommand,
	UpdateInfoPostCommand,
)

POST_ID = UUID("c013c8c0-6a1a-4f3d-bbf2-d9c5d3776752")


def event_command() -> CreateEventCommand:
	return CreateEventCommand(
		eventbrite_id="event-123",
		name="Community meetup",
		description="An evening event",
		starts_at=datetime(2026, 10, 1, 18, 0, tzinfo=timezone.utc),
		ends_at=datetime(2026, 10, 1, 20, 0, tzinfo=timezone.utc),
		venue="Main hall",
		status="published",
		eventbrite_metadata={"source": "eventbrite"},
	)


def test_create_event_adds_commits_refreshes_and_returns_event(db_session: Mock) -> None:
	# The service depends on a SQLAlchemy session, but this unit test must not
	# connect to PostgreSQL. spec=Session prevents calls to unknown methods.

	result = AdminService(db_session).create_event(event_command())

	assert isinstance(result, Event)
	assert result.name == "Community meetup"
	db_session.add.assert_called_once_with(result)
	db_session.commit.assert_called_once_with()
	db_session.refresh.assert_called_once_with(result)
	db_session.rollback.assert_not_called()


def test_create_event_turns_duplicate_eventbrite_id_into_value_error(
	db_session: Mock,
) -> None:
	# Make commit behave like PostgreSQL when a unique eventbrite_id is reused.
	db_session.commit.side_effect = IntegrityError(
		"insert event",
		{},
		UniqueViolation("duplicate eventbrite_id"),
	)

	with pytest.raises(ValueError, match="eventbrite_id already exists"):
		AdminService(db_session).create_event(event_command())

	db_session.rollback.assert_called_once_with()
	db_session.refresh.assert_not_called()


def test_create_event_turns_other_integrity_errors_into_runtime_error(
	db_session: Mock,
) -> None:
	# An IntegrityError without UniqueViolation represents another database
	# constraint failure and should follow the service's generic error path.
	db_session.commit.side_effect = IntegrityError(
		"insert event",
		{},
		Exception("unexpected constraint"),
	)

	with pytest.raises(RuntimeError, match="Unexpected database integrity error"):
		AdminService(db_session).create_event(event_command())

	db_session.rollback.assert_called_once_with()
	db_session.refresh.assert_not_called()


def test_create_event_turns_unexpected_errors_into_runtime_error(
	db_session: Mock,
) -> None:
	# Simulate a non-IntegrityError failure such as a lost database connection.
	db_session.commit.side_effect = OSError("database unavailable")

	with pytest.raises(RuntimeError, match="Unexpected error occurred"):
		AdminService(db_session).create_event(event_command())

	db_session.rollback.assert_called_once_with()
	db_session.refresh.assert_not_called()


def test_list_events_orders_by_start_time(db_session: Mock) -> None:
	events = [
		Event(name="Earlier", starts_at=datetime(2026, 10, 1, tzinfo=timezone.utc)),
		Event(name="Later", starts_at=datetime(2026, 11, 1, tzinfo=timezone.utc)),
	]
	db_session.query.return_value.order_by.return_value.all.return_value = events

	result = AdminService(db_session).list_events()

	assert result == events
	db_session.query.assert_called_once_with(Event)
	db_session.query.return_value.order_by.assert_called_once_with(Event.starts_at)


def test_list_events_reports_database_error(db_session: Mock) -> None:
	db_session.query.return_value.order_by.return_value.all.side_effect = OSError(
		"database unavailable"
	)

	with pytest.raises(RuntimeError, match="listing events"):
		AdminService(db_session).list_events()


def test_create_info_post_adds_commits_refreshes_and_returns_post(
	db_session: Mock,
) -> None:
	command = CreateInfoPostCommand(
		title="Visa renewal",
		content="Visit the local office.",
	)

	result = AdminService(db_session).create_info_post(command)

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
			result = AdminService(db_session).create_info_post(
				CreateInfoPostCommand(title="Visa renewal", content="Details")
			)

			assert isinstance(result.id, UUID)
	finally:
		engine.dispose()


def test_create_info_post_rolls_back_on_database_error(db_session: Mock) -> None:
	db_session.commit.side_effect = OSError("database unavailable")

	with pytest.raises(RuntimeError, match="creating info post"):
		AdminService(db_session).create_info_post(
			CreateInfoPostCommand(title="Visa renewal", content="Details")
		)

	db_session.rollback.assert_called_once_with()
	db_session.refresh.assert_not_called()


def test_list_info_posts_orders_by_id(db_session: Mock) -> None:
	posts = [InfoPost(id=POST_ID, title="First", content="One")]
	db_session.query.return_value.order_by.return_value.all.return_value = posts

	result = AdminService(db_session).list_info_posts()

	assert result == posts
	db_session.query.return_value.order_by.assert_called_once_with(InfoPost.id)


def test_get_info_post_returns_not_found(db_session: Mock) -> None:
	db_session.query.return_value.filter.return_value.first.return_value = None

	with pytest.raises(ValueError, match="Info post not found"):
		AdminService(db_session).get_info_post(POST_ID)


def test_update_info_post_changes_only_supplied_fields(db_session: Mock) -> None:
	post = InfoPost(id=POST_ID, title="Old title", content="Existing details")
	db_session.query.return_value.filter.return_value.first.return_value = post

	result = AdminService(db_session).update_info_post(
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

	result = AdminService(db_session).update_info_post(
		POST_ID,
		UpdateInfoPostCommand(title=None, content=None),
	)

	assert result is post
	db_session.commit.assert_not_called()


def test_delete_info_post_deletes_and_commits(db_session: Mock) -> None:
	post = InfoPost(id=POST_ID, title="Title", content="Details")
	db_session.query.return_value.filter.return_value.first.return_value = post

	AdminService(db_session).delete_info_post(POST_ID)

	db_session.delete.assert_called_once_with(post)
	db_session.commit.assert_called_once_with()
