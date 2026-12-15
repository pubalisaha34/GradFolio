"""Domain Readiness tables (report Tables 27 to 29).

The frameworks themselves are configured in app/domains/frameworks.json. `domains` and
`domain_competencies` hold a copy of that config (kept in step by
app/domains/service.py: sync_frameworks), so other tables, for example jobs, can refer
to a domain by id. `domain_assessments` keeps each saved readiness result.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.types import JSONType


class Domain(Base):
    """A professional domain, e.g. Software Engineering or Cybersecurity."""

    __tablename__ = "domains"

    domain_id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)  # stable id from the config, e.g. "cybersecurity"
    name: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    # False when a domain was removed from the config; its old assessments are kept.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    competencies: Mapped[list["DomainCompetency"]] = relationship(
        back_populates="domain", cascade="all, delete-orphan", order_by="DomainCompetency.competency_id"
    )


class DomainCompetency(Base):
    """One weighted competency category of a domain, with the skills and keywords that count as evidence."""

    __tablename__ = "domain_competencies"
    __table_args__ = (UniqueConstraint("domain_id", "key", name="uq_domain_competencies_domain_key"),)

    competency_id: Mapped[int] = mapped_column(primary_key=True)
    domain_id: Mapped[int] = mapped_column(ForeignKey("domains.domain_id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(100))
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 3))  # the weights of one domain add up to 1
    # {"skills": [...], "keywords": [...], "sources": [...]} as in the config file.
    evidence_keywords: Mapped[dict | None] = mapped_column(JSONType)

    domain: Mapped[Domain] = relationship(back_populates="competencies")


class DomainAssessment(Base):
    """A saved readiness result of one student for one domain."""

    __tablename__ = "domain_assessments"

    assessment_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.student_id", ondelete="CASCADE"), index=True)
    domain_id: Mapped[int] = mapped_column(ForeignKey("domains.domain_id", ondelete="CASCADE"), index=True)
    # The resume version whose verified data was used (empty if the profile was filled in by hand).
    resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.resume_id", ondelete="SET NULL"), index=True)
    readiness_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    # The whole result: per-competency evidence, strengths, gaps and next steps.
    competency_breakdown: Mapped[dict | None] = mapped_column(JSONType)
    # Which frameworks config produced the score, so old results stay explainable after a change.
    config_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    domain: Mapped[Domain] = relationship()
