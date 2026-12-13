"""seed default admin

Revision ID: b8c2f0a14d37
Revises: 07d465513cb4
Create Date: 2026-12-12 16:50:00

"""
from uuid import uuid4

from alembic import op
from pwdlib import PasswordHash
import sqlalchemy as sa


revision: str = "b8c2f0a14d37"
down_revision: str | None = "07d465513cb4"
branch_labels: str | None = None
depends_on: str | None = None

ADMIN_EMAIL = "example@email.com"
ADMIN_PASSWORD = ADMIN_EMAIL
PASSWORD_HASHER = PasswordHash.recommended()


def upgrade() -> None:
    bind = op.get_bind()
    admins = sa.table(
        "admins",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("email", sa.String(length=320)),
        sa.column("password_hash", sa.String(length=255)),
    )

    existing_admin = bind.execute(
        sa.select(admins.c.id).where(admins.c.email == ADMIN_EMAIL)
    ).first()
    if existing_admin is not None:
        return

    bind.execute(
        admins.insert().values(
            id=uuid4(),
            email=ADMIN_EMAIL,
            password_hash=PASSWORD_HASHER.hash(ADMIN_PASSWORD),
        )
    )


def downgrade() -> None:
    # Preserve the account and any password change made after it was seeded.
    pass
