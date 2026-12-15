"""Departments, the skill taxonomy and the many-to-many link tables for skills."""

from sqlalchemy import Column, ForeignKey, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Department(Base):
    __tablename__ = "departments"

    department_id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # e.g. "IT"
    name: Mapped[str] = mapped_column(String(120))  # e.g. "Information Technology"


class Skill(Base):
    """One skill, stored once under its canonical name.

    `parent_skill_id` lets skills form families, e.g. "React" -> "JavaScript".
    """

    __tablename__ = "skills"

    skill_id: Mapped[int] = mapped_column(primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    category: Mapped[str | None] = mapped_column(String(50))  # e.g. "language", "framework"
    parent_skill_id: Mapped[int | None] = mapped_column(ForeignKey("skills.skill_id", ondelete="SET NULL"))

    parent: Mapped["Skill | None"] = relationship(remote_side=[skill_id], back_populates="children")
    children: Mapped[list["Skill"]] = relationship(back_populates="parent")


# --- Link tables for M : N relationships (section 11.4) -----------------------

# Student Profile  <-- possesses -->  Skill
student_skill = Table(
    "student_skill",
    Base.metadata,
    Column("student_id", ForeignKey("student_profiles.student_id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.skill_id", ondelete="CASCADE"), primary_key=True),
)

# Project  <-- uses -->  Skill
project_skill = Table(
    "project_skill",
    Base.metadata,
    Column("project_id", ForeignKey("projects.project_id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.skill_id", ondelete="CASCADE"), primary_key=True),
)
