"""Jobs and matching: job posting details, eligible departments, and explainable match results.

Revision ID: 0004_jobs_matching
Revises: 0003
Create Date: 2026-12-15 23:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_jobs_matching"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _json() -> sa.types.TypeEngine:
    """JSONB on PostgreSQL, plain JSON elsewhere (same as app/models/types.py)."""
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    # Which departments may apply to a job (no rows = every department).
    op.create_table(
        "job_department",
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.department_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.job_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("job_id", "department_id"),
    )

    # Job posting details used by the match score and shown to students.
    op.add_column("jobs", sa.Column("min_experience_months", sa.Integer(), nullable=True))
    op.add_column("jobs", sa.Column("preferred_certifications", _json(), nullable=True))
    op.add_column("jobs", sa.Column("location", sa.String(length=120), nullable=True))
    op.add_column("jobs", sa.Column("ctc_lpa", sa.Numeric(precision=6, scale=2), nullable=True))
    op.add_column("jobs", sa.Column("application_deadline", sa.Date(), nullable=True))

    # The explanation behind each match score.
    op.add_column("job_match_results", sa.Column("partial_skills", _json(), nullable=True))
    op.add_column("job_match_results", sa.Column("ineligibility_reasons", _json(), nullable=True))
    op.add_column("job_match_results", sa.Column("explanation", _json(), nullable=True))
    op.add_column("job_match_results", sa.Column("weights_version", sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column("job_match_results", "weights_version")
    op.drop_column("job_match_results", "explanation")
    op.drop_column("job_match_results", "ineligibility_reasons")
    op.drop_column("job_match_results", "partial_skills")
    op.drop_column("jobs", "application_deadline")
    op.drop_column("jobs", "ctc_lpa")
    op.drop_column("jobs", "location")
    op.drop_column("jobs", "preferred_certifications")
    op.drop_column("jobs", "min_experience_months")
    op.drop_table("job_department")
