"""Jobs, their skill requirements and match results (ER Part B)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.academic import Skill
from app.models.company import Company, PlacementDrive, RecruiterProfile
from app.models.enums import JobStatus, RequirementType
from app.models.types import JSONType, str_enum


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"

    job_id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.company_id"), index=True)
    recruiter_id: Mapped[int | None] = mapped_column(
        ForeignKey("recruiter_profiles.recruiter_id", ondelete="SET NULL"), index=True
    )
    drive_id: Mapped[int | None] = mapped_column(
        ForeignKey("placement_drives.drive_id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)

    # --- Eligibility criteria (the "hard gate", checked before any score) ---
    min_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    max_active_backlogs: Mapped[int | None] = mapped_column(Integer)
    eligible_grad_year: Mapped[int | None] = mapped_column(Integer)

    status: Mapped[JobStatus] = mapped_column(str_enum(JobStatus), default=JobStatus.DRAFT)

    company: Mapped[Company] = relationship()
    recruiter: Mapped[RecruiterProfile | None] = relationship()
    drive: Mapped[PlacementDrive | None] = relationship()
    requirements: Mapped[list["JobRequirement"]] = relationship(back_populates="job", cascade="all, delete-orphan")


class JobRequirement(Base):
    """One skill a job asks for, and whether it is required or just preferred."""

    __tablename__ = "job_requirements"

    requirement_id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.job_id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.skill_id"), index=True)
    requirement_type: Mapped[RequirementType] = mapped_column(
        str_enum(RequirementType), default=RequirementType.REQUIRED
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=False)

    job: Mapped[Job] = relationship(back_populates="requirements")
    skill: Mapped[Skill] = relationship()


class JobMatchResult(Base):
    """The outcome of matching one student against one job (filled by module 7, later)."""

    __tablename__ = "job_match_results"
    # Fast lookup of "this student's result for this job" (section 11.4).
    __table_args__ = (Index("ix_job_match_results_student_job", "student_id", "job_id"),)

    match_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.student_id", ondelete="CASCADE"))
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.job_id", ondelete="CASCADE"), index=True)
    resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.resume_id", ondelete="SET NULL"))
    is_eligible: Mapped[bool] = mapped_column(Boolean)
    overall_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # empty when not eligible
    matched_skills: Mapped[list | None] = mapped_column(JSONType)
    missing_skills: Mapped[list | None] = mapped_column(JSONType)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
