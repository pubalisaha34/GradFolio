"""Domain readiness: domains, their weighted competencies and saved assessments.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15 22:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "domains",
        sa.Column("domain_id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("domain_id", name=op.f("pk_domains")),
        sa.UniqueConstraint("name", name=op.f("uq_domains_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_domains_slug")),
    )
    op.create_table(
        "domain_competencies",
        sa.Column("competency_id", sa.Integer(), nullable=False),
        sa.Column("domain_id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("weight", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("evidence_keywords", JSON, nullable=True),
        sa.ForeignKeyConstraint(["domain_id"], ["domains.domain_id"],
                                name=op.f("fk_domain_competencies_domain_id_domains"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("competency_id", name=op.f("pk_domain_competencies")),
        sa.UniqueConstraint("domain_id", "key", name="uq_domain_competencies_domain_key"),
    )
    op.create_index(op.f("ix_domain_competencies_domain_id"), "domain_competencies", ["domain_id"], unique=False)
    op.create_table(
        "domain_assessments",
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("domain_id", sa.Integer(), nullable=False),
        sa.Column("resume_id", sa.Integer(), nullable=True),
        sa.Column("readiness_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("competency_breakdown", JSON, nullable=True),
        sa.Column("config_version", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["domain_id"], ["domains.domain_id"],
                                name=op.f("fk_domain_assessments_domain_id_domains"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.resume_id"],
                                name=op.f("fk_domain_assessments_resume_id_resumes"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["student_profiles.student_id"],
                                name=op.f("fk_domain_assessments_student_id_student_profiles"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("assessment_id", name=op.f("pk_domain_assessments")),
    )
    op.create_index(op.f("ix_domain_assessments_domain_id"), "domain_assessments", ["domain_id"], unique=False)
    op.create_index(op.f("ix_domain_assessments_resume_id"), "domain_assessments", ["resume_id"], unique=False)
    op.create_index(op.f("ix_domain_assessments_student_id"), "domain_assessments", ["student_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_domain_assessments_student_id"), table_name="domain_assessments")
    op.drop_index(op.f("ix_domain_assessments_resume_id"), table_name="domain_assessments")
    op.drop_index(op.f("ix_domain_assessments_domain_id"), table_name="domain_assessments")
    op.drop_table("domain_assessments")
    op.drop_index(op.f("ix_domain_competencies_domain_id"), table_name="domain_competencies")
    op.drop_table("domain_competencies")
    op.drop_table("domains")
