"""Jobs, their skill requirements and match results (ER Part B)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.academic import Department, Skill
from app.models.company import Company, PlacementDrive, RecruiterProfile
from app.models.enums import JobStatus, RequirementType
from app.models.types import JSONType, str_enum


# Job  <-- open to -->  Department  (M : N). No rows means "open to every department".
job_department = Table(
    "job_department",
    Base.metadata,
    Column("job_id", ForeignKey("jobs.job_id", ondelete="CASCADE"), primary_key=True),
    Column("department_id", ForeignKey("departments.department_id", ondelete="CASCADE"), primary_key=True),
)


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

    # --- What the job asks for beyond skills (used by the match score, not the gate) ---
    # Months of internship or work experience the recruiter would like (0 or empty = freshers welcome).
    min_experience_months: Mapped[int | None] = mapped_column(Integer)
    # Certifications the recruiter values, as free text, e.g. ["AWS Cloud Practitioner"].
    preferred_certifications: Mapped[list | None] = mapped_column(JSONType)

    # --- Shown to students ---
    location: Mapped[str | None] = mapped_column(String(120))
    ctc_lpa: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))  # cost to company, lakh per annum
    application_deadline: Mapped[date | None] = mapped_column(Date)

    status: Mapped[JobStatus] = mapped_column(str_enum(JobStatus), default=JobStatus.DRAFT)

    company: Mapped[Company] = relationship()
    recruiter: Mapped[RecruiterProfile | None] = relationship()
    drive: Mapped[PlacementDrive | None] = relationship()
    requirements: Mapped[list["JobRequirement"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    # Departments allowed to apply; an empty list means all departments.
    eligible_departments: Mapped[list[Department]] = relationship(
        secondary=job_department, order_by=Department.code
    )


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
    """The outcome of matching one student against one job (module 7, app/matching).

    The latest row for a (student, job) pair is refreshed whenever the student looks at
    jobs. When the student applies, the row is frozen as the application's snapshot
    (applications.match_id) and later refreshes write a new row instead.
    """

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
    # Related skills that count half (e.g. job wants Django, student knows Flask).
    partial_skills: Mapped[list | None] = mapped_column(JSONType)
    # Why the student is not eligible (empty when eligible).
    ineligibility_reasons: Mapped[list | None] = mapped_column(JSONType)
    # Everything behind the score: component scores, weights, relevant projects, suggestions.
    explanation: Mapped[dict | None] = mapped_column(JSONType)
    # Version of the weights file used, so old results stay traceable.
    weights_version: Mapped[str | None] = mapped_column(String(40))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
