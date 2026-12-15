"""Companies, recruiters and placement drives (ER Part B)."""

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import DriveStatus
from app.models.types import str_enum
from app.models.user import User


class Company(TimestampMixin, Base):
    __tablename__ = "companies"

    company_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    industry: Mapped[str | None] = mapped_column(String(100))
    website: Mapped[str | None] = mapped_column(String(300))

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


class PlacementDrive(TimestampMixin, Base):
    """A campus drive run by the placement cell for one company."""

    __tablename__ = "placement_drives"

    drive_id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.company_id"), index=True)
    # The placement-cell user who created the drive.
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200))
    academic_year: Mapped[str] = mapped_column(String(9))  # e.g. "2026-2027"
    status: Mapped[DriveStatus] = mapped_column(str_enum(DriveStatus), default=DriveStatus.DRAFT)

    company: Mapped[Company] = relationship()
