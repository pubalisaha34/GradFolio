"""Student profile and the evidence attached to it (ER Part A)."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.academic import Department, Skill, project_skill, student_skill

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.resume import Resume
    from app.models.user import User


class StudentProfile(TimestampMixin, Base):
    __tablename__ = "student_profiles"

    student_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), unique=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.department_id"), index=True)
    roll_number: Mapped[str | None] = mapped_column(String(30), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    # Numeric(4, 2) stores values like 8.40 exactly (no floating-point surprises).
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    active_backlogs: Mapped[int] = mapped_column(Integer, default=0)
    achievements: Mapped[str | None] = mapped_column(Text)
    # Set by the placement cell once the academic details are checked against college records (FR-P1).
    records_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    user: Mapped["User"] = relationship(back_populates="student_profile")
    department: Mapped[Department | None] = relationship()
    skills: Mapped[list[Skill]] = relationship(secondary=student_skill, order_by=Skill.canonical_name)
    projects: Mapped[list["Project"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    experiences: Mapped[list["Experience"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    certifications: Mapped[list["Certification"]] = relationship(
        back_populates="student", cascade="all, delete-orphan"
    )
    resumes: Mapped[list["Resume"]] = relationship(back_populates="student", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(back_populates="student")

    # Convenience read-only values used by the API responses.
    @property
    def email(self) -> str:
        return self.user.email

    @property
    def department_code(self) -> str | None:
        return self.department.code if self.department else None


class Project(Base):
    __tablename__ = "projects"

    project_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.student_id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    # Free-text as written by the student; the structured version is `skills`.
    tech_stack: Mapped[str | None] = mapped_column(String(300))

    student: Mapped[StudentProfile] = relationship(back_populates="projects")
    skills: Mapped[list[Skill]] = relationship(secondary=project_skill)


class Experience(Base):
    """An internship or job the student has done."""

    __tablename__ = "experiences"

    experience_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.student_id", ondelete="CASCADE"), index=True)
    organization: Mapped[str] = mapped_column(String(200))
    role_title: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # empty = ongoing

    student: Mapped[StudentProfile] = relationship(back_populates="experiences")


class Certification(Base):
    __tablename__ = "certifications"

    certification_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.student_id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date | None] = mapped_column(Date)

    student: Mapped[StudentProfile] = relationship(back_populates="certifications")
