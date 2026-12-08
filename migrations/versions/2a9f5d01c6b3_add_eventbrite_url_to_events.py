"""add eventbrite checkout URL to events

Revision ID: 2a9f5d01c6b3
Revises: 07d465513cb4
Create Date: 2026-12-08 11:27:38.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2a9f5d01c6b3"
down_revision: Union[str, Sequence[str], None] = "07d465513cb4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column("eventbrite_url", sa.String(length=2048), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("events", "eventbrite_url")
