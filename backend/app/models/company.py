"""Companies, recruiters and placement drives (ER Part B)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import Column, Date, ForeignKey, Integer, Numeric, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.academic import Department
from app.models.enums import DriveStatus
from app.models.types import str_enum
from app.models.user import User


class Company(TimestampMixin, Base):
    __tablename__ = "companies"

    company_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    industry: Mapped[str | None] = mapped_column(String(100))
    website: Mapped[str | None] = mapped_column(String(300))
    # Company profile fields the recruiter maintains (FR-R1).
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(200))

    recruiters: Mapped[list["RecruiterProfile"]] = relationship(back_populates="company")


class RecruiterProfile(TimestampMixin, Base):
    __tablename__ = "recruiter_profiles"

    recruiter_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), unique=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.company_id"), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    designation: Mapped[str | None] = mapped_column(String(120))

    user: Mapped[User] = relationship(back_populates="recruiter_profile")
    company: Mapped[Company] = relationship(back_populates="recruiters")


# Placement Drive  <-- open to -->  Department  (M : N): the drive's department rule.
# No rows for a drive means "all departments".
drive_department = Table(
    "drive_department",
    Base.metadata,
    Column("drive_id", ForeignKey("placement_drives.drive_id", ondelete="CASCADE"), primary_key=True),
    Column("department_id", ForeignKey("departments.department_id", ondelete="CASCADE"), primary_key=True),
)


class PlacementDrive(TimestampMixin, Base):
    """A campus drive run by the placement cell for one company.

    The eligibility fields are the institution-level rules the placement cell sets
    (FR-P4). They apply on top of each job's own rules: a student must pass both.
    Empty means "no rule".
    """

    __tablename__ = "placement_drives"

    drive_id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.company_id"), index=True)
    # The placement-cell user who created the drive.
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200))
    academic_year: Mapped[str] = mapped_column(String(9))  # e.g. "2026-2027"
    status: Mapped[DriveStatus] = mapped_column(str_enum(DriveStatus), default=DriveStatus.DRAFT)
    drive_date: Mapped[date | None] = mapped_column(Date)
    venue: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)

    # --- Institution-level eligibility rules ---
    min_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    max_active_backlogs: Mapped[int | None] = mapped_column(Integer)
    eligible_grad_year: Mapped[int | None] = mapped_column(Integer)

    company: Mapped[Company] = relationship()
    eligible_departments: Mapped[list[Department]] = relationship(
        secondary=drive_department, order_by=Department.code
    )
