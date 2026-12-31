"""add guest_sessions, analytics_events, was_guest

Revision ID: g2h3i4j5k6l7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-30 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "g2h3i4j5k6l7"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GUEST_OWNED_TABLES = ["atoms", "education", "certification", "profile_file", "generated_document"]


def upgrade() -> None:
    """Upgrade schema."""
    # Create guest_sessions table
    op.create_table(
        "guest_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ip_address", sa.String(), nullable=False, index=True),
        sa.Column("tailor_runs_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create analytics_events table
    op.create_table(
        "analytics_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event", sa.String(), nullable=False, index=True),
        sa.Column("user_id", sa.Uuid(), nullable=True, index=True),
        sa.Column("guest_session_id", sa.Uuid(), nullable=True, index=True),
        sa.Column(
            "timestamp",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "metadata_json",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["guest_session_id"], ["guest_sessions.id"], ondelete="SET NULL"),
    )

    # Add guest_session_id columns to guest-owned tables with FK + check constraint
    for table in GUEST_OWNED_TABLES:
        op.add_column(
            table,
            sa.Column("guest_session_id", sa.Uuid(), nullable=True, index=True),
        )
        op.create_foreign_key(
            f"fk_{table}_guest_session_id",
            table,
            "guest_sessions",
            ["guest_session_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_check_constraint(
            f"chk_{table}_user_or_guest",
            table,
            "(user_id IS NOT NULL) OR (guest_session_id IS NOT NULL)",
        )

    # Add was_guest column to users
    op.add_column(
        "users",
        sa.Column("was_guest", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Remove was_guest column from users
    op.drop_column("users", "was_guest")

    # Drop check constraints, FKs, and guest_session_id columns from guest-owned tables
    for table in GUEST_OWNED_TABLES:
        op.drop_constraint(f"chk_{table}_user_or_guest", table, type_="check")
        op.drop_constraint(f"fk_{table}_guest_session_id", table, type_="foreignkey")
        op.drop_column(table, "guest_session_id")

    # Drop tables
    op.drop_table("analytics_events")
    op.drop_table("guest_sessions")
