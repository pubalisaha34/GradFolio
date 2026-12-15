"""Recruiter and placement cell dashboards: company profile, drive details and
eligibility rules, the drive-to-department link and student record verification.

Revision ID: 0005
Revises: 0004_jobs_matching
Create Date: 2026-12-15 23:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004_jobs_matching"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Company profile (FR-R1)
    op.add_column("companies", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("companies", sa.Column("location", sa.String(length=200), nullable=True))

    # Placement drive details and institution-level eligibility rules (FR-P3, FR-P4)
    op.add_column("placement_drives", sa.Column("drive_date", sa.Date(), nullable=True))
    op.add_column("placement_drives", sa.Column("venue", sa.String(length=200), nullable=True))
    op.add_column("placement_drives", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column("placement_drives", sa.Column("min_cgpa", sa.Numeric(precision=4, scale=2), nullable=True))
    op.add_column("placement_drives", sa.Column("max_active_backlogs", sa.Integer(), nullable=True))
    op.add_column("placement_drives", sa.Column("eligible_grad_year", sa.Integer(), nullable=True))

    op.create_table(
        "drive_department",
        sa.Column("drive_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.department_id"],
            name=op.f("fk_drive_department_department_id_departments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["drive_id"],
            ["placement_drives.drive_id"],
            name=op.f("fk_drive_department_drive_id_placement_drives"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("drive_id", "department_id", name=op.f("pk_drive_department")),
    )

    # Student record verification by the placement cell (FR-P1)
    op.add_column(
        "student_profiles",
        sa.Column("records_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("student_profiles", "records_verified")
    op.drop_table("drive_department")
    for column in ("eligible_grad_year", "max_active_backlogs", "min_cgpa", "notes", "venue", "drive_date"):
        op.drop_column("placement_drives", column)
    op.drop_column("companies", "location")
    op.drop_column("companies", "description")
