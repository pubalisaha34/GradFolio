"""In-app notifications: a headline and a link for each notification, and an index
for counting a user's unread notifications quickly.

The notifications table itself has existed since the initial schema (0001).

Revision ID: 0006_notifications
Revises: 0005
Create Date: 2026-12-15 23:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_notifications"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("notifications", sa.Column("title", sa.String(length=200), nullable=True))
    op.add_column("notifications", sa.Column("link", sa.String(length=300), nullable=True))
    op.create_index("ix_notifications_user_id_is_read", "notifications", ["user_id", "is_read"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_notifications_user_id_is_read", table_name="notifications")
    op.drop_column("notifications", "link")
    op.drop_column("notifications", "title")
