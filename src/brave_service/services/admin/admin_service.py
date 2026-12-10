from uuid import UUID

from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from brave_service.database.models import Event, InfoPost
from .event_models import (
	CreateEventCommand,
	UpdateEventCommand,
	DeleteEventCommand,
)
from .info_post_models import CreateInfoPostCommand, UpdateInfoPostCommand

from . import admin_helpers

class AdminService:
	def __init__(self, db: Session):
		self.db = db

	def create_event(self, command: CreateEventCommand) -> Event:
		event = admin_helpers.event_from_command(command)
		self.db.add(event)
		try:
			self.db.commit()
		except IntegrityError as exc:
			self.db.rollback()
			# PostgreSQL uses UniqueViolation for duplicate IDs; other integrity errors
			# are unexpected and should not be reported as a conflict.
			if isinstance(exc.orig, UniqueViolation):
				raise ValueError(
					"An event with this eventbrite_id already exists"
				) from exc
			raise RuntimeError(
				"Unexpected database integrity error while creating event"
			) from exc
		except Exception as exc:
			self.db.rollback()
			raise RuntimeError("Unexpected error occurred while creating event") from exc
		self.db.refresh(event)
		return event

	def get_event(self, event_id: UUID) -> Event:
		try:
			event = self.db.query(Event).filter(Event.id == event_id).first()
		except OSError as error:
			raise RuntimeError(
				"Unexpected error occurred while getting event",
			) from error
		if event is None:
			raise ValueError("Event not found")
		return event

	def list_events(self) -> list[Event]:
		try:
			return self.db.query(Event).order_by(Event.starts_at).all()
		except (OSError, SQLAlchemyError) as error:
			raise RuntimeError(
				"Unexpected error occurred while listing events"
			) from error

	def update_event(self, event_id: UUID, command: UpdateEventCommand) -> Event:
		event = self.get_event(event_id)
		if not (
			command.name
			or command.description
			or command.starts_at
			or command.ends_at
			or command.venue
			or command.status
			or command.eventbrite_metadata
			or command.eventbrite_url_is_set
		):
			return event

		# Merge the supplied fields onto the existing row so unchanged fields
		# retain their previous values.
		for field, value in admin_helpers.event_from_update(command).items():
			if value is not None or (
				field == "eventbrite_url" and command.eventbrite_url_is_set
			):
				setattr(event, field, value)

		try:
			self.db.commit()
			self.db.refresh(event)
		except OSError as error:
			raise RuntimeError(
				"Unexpected error occurred while updating event",
			) from error
		return event

	def delete_event(self, event_id: UUID) -> None:
		# Load the row through the query layer so the handler can rely on the
		# same error handling as the other methods.
		event = self.get_event(event_id)
		self.db.delete(event)
		try:
			self.db.commit()
		except OSError as error:
			raise RuntimeError(
				"Unexpected error occurred while deleting event",
			) from error
		return None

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
			return self.db.query(InfoPost).order_by(InfoPost.id).all()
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