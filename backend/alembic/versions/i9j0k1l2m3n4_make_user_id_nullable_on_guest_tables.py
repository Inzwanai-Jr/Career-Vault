"""make user_id nullable on guest-owned tables

Revision ID: i9j0k1l2m3n4
Revises: h4i5j6k7l8m9
Create Date: 2026-12-31 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "i9j0k1l2m3n4"
down_revision: str | Sequence[str] | None = "h4i5j6k7l8m9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GUEST_OWNED_TABLES = ["atoms", "education", "certification", "profile_file", "generated_document"]


def upgrade() -> None:
    """Make user_id nullable on guest-owned tables so guest rows can omit it."""
    for table in GUEST_OWNED_TABLES:
        op.alter_column(table, "user_id", nullable=True, existing_type=sa.Uuid())


def downgrade() -> None:
    """Restore user_id NOT NULL on guest-owned tables."""
    for table in reversed(GUEST_OWNED_TABLES):
        op.alter_column(table, "user_id", nullable=False, existing_type=sa.Uuid())
