"""Resume versions and their analyses (ER Part A).

Uploading and parsing: app/api/routes/resumes.py and the app/resume package.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ParseStatus
from app.models.student import StudentProfile
from app.models.types import JSONType, str_enum


class Resume(Base):
    """One uploaded resume file. A new upload creates a new version; old ones are kept."""

    __tablename__ = "resumes"
    __table_args__ = (UniqueConstraint("student_id", "version_no", name="uq_resumes_student_version"),)

    resume_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.student_id", ondelete="CASCADE"), index=True)
    # Key of the PDF in file storage (S3 / MinIO). The PDF itself is not in the database.
    file_key: Mapped[str] = mapped_column(String(300))
    # The file name the student uploaded, shown in the version list.
    original_filename: Mapped[str | None] = mapped_column(String(255))
    version_no: Mapped[int] = mapped_column(Integer)
    parse_status: Mapped[ParseStatus] = mapped_column(str_enum(ParseStatus), default=ParseStatus.PENDING)
    # Raw parser output (fields + confidence values); its shape may vary, hence JSON.
    parsed_data: Mapped[dict | None] = mapped_column(JSONType)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student: Mapped[StudentProfile] = relationship(back_populates="resumes")
    analyses: Mapped[list["ResumeAnalysis"]] = relationship(back_populates="resume", cascade="all, delete-orphan")


class ResumeAnalysis(Base):
    """One scoring run of a resume. A resume can be re-scored when the rules change."""

    __tablename__ = "resume_analyses"

    analysis_id: Mapped[int] = mapped_column(primary_key=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("resumes.resume_id", ondelete="CASCADE"), index=True)
    quality_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    ats_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    feedback_text: Mapped[str | None] = mapped_column(Text)
    # Every check behind the two scores (what passed, what failed, suggestions).
    details: Mapped[dict | None] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    resume: Mapped[Resume] = relationship(back_populates="analyses")
