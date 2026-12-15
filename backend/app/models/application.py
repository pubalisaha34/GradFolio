"""Applications, interview rounds and offers (ER Part B)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import ApplicationStatus, OfferStatus, RoundResult
from app.models.job import Job, JobMatchResult
from app.models.student import StudentProfile
from app.models.types import str_enum

# Application  <-- attends -->  Interview Round  (M : N, with the round's result)
application_round = Table(
    "application_round",
    Base.metadata,
    Column("application_id", ForeignKey("applications.application_id", ondelete="CASCADE"), primary_key=True),
    Column("round_id", ForeignKey("interview_rounds.round_id", ondelete="CASCADE"), primary_key=True),
    Column("result", str_enum(RoundResult), nullable=False, default=RoundResult.SCHEDULED),
)


class Application(TimestampMixin, Base):
    __tablename__ = "applications"
    # A student can apply to a job only once.
    __table_args__ = (UniqueConstraint("job_id", "student_id", name="uq_applications_job_student"),)

    application_id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.job_id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.student_id", ondelete="CASCADE"), index=True
    )
    resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.resume_id", ondelete="SET NULL"))
    # Snapshot of the match the recruiter saw when the student applied (keeps decisions auditable).
    match_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_match_results.match_id", ondelete="SET NULL"), unique=True
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        str_enum(ApplicationStatus), default=ApplicationStatus.APPLIED
    )
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    job: Mapped[Job] = relationship()
    student: Mapped[StudentProfile] = relationship(back_populates="applications")
    match: Mapped[JobMatchResult | None] = relationship()
    rounds: Mapped[list["InterviewRound"]] = relationship(secondary=application_round, back_populates="applications")
    offer: Mapped["Offer | None"] = relationship(back_populates="application", uselist=False)


class InterviewRound(Base):
    __tablename__ = "interview_rounds"
    __table_args__ = (UniqueConstraint("job_id", "round_no", name="uq_interview_rounds_job_round"),)

    round_id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.job_id", ondelete="CASCADE"), index=True)
    round_no: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(120))  # e.g. "Technical interview"
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    applications: Mapped[list[Application]] = relationship(secondary=application_round, back_populates="rounds")


class Offer(TimestampMixin, Base):
    __tablename__ = "offers"

    offer_id: Mapped[int] = mapped_column(primary_key=True)
    # unique=True: an application results in at most one offer.
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.application_id", ondelete="CASCADE"), unique=True
    )
    ctc_lpa: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))  # cost to company, lakh per annum
    joining_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[OfferStatus] = mapped_column(str_enum(OfferStatus), default=OfferStatus.EXTENDED)

    application: Mapped[Application] = relationship(back_populates="offer")
