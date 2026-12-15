"""Request and response shapes for resume upload, review and scoring."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ParseStatus

# --- What the student sends back from the review screen ----------------------
# These mirror the parser's output (app/resume/parser.py) minus the confidence values.


class VerifiedContact(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    linkedin: str | None = Field(default=None, max_length=300)
    github: str | None = Field(default=None, max_length=300)
    website: str | None = Field(default=None, max_length=300)


class VerifiedEducation(BaseModel):
    institution: str | None = Field(default=None, max_length=200)
    degree: str | None = Field(default=None, max_length=200)
    start_year: int | None = Field(default=None, ge=1980, le=2100)
    end_year: int | None = Field(default=None, ge=1980, le=2100)
    score: float | None = Field(default=None, ge=0, le=100)
    score_type: str | None = Field(default=None, pattern="^(cgpa|percentage)$")


class VerifiedProject(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    tech_stack: str | None = Field(default=None, max_length=300)


class VerifiedExperience(BaseModel):
    organization: str = Field(min_length=1, max_length=200)
    role_title: str = Field(min_length=1, max_length=200)
    start_date: date | None = None
    end_date: date | None = None
    # Not stored in the experiences table, but used by the quality checks.
    description: str | None = None


class VerifiedCertification(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None


class VerifiedResume(BaseModel):
    """The parsed resume after the student has checked and corrected it."""

    contact: VerifiedContact = VerifiedContact()
    summary: str | None = None
    education: list[VerifiedEducation] = Field(default=[], max_length=20)
    skills: list[str] = Field(default=[], max_length=100)
    projects: list[VerifiedProject] = Field(default=[], max_length=30)
    experience: list[VerifiedExperience] = Field(default=[], max_length=30)
    certifications: list[VerifiedCertification] = Field(default=[], max_length=50)
    achievements: list[str] = Field(default=[], max_length=50)


# --- Responses ---------------------------------------------------------------


class ScoreCheck(BaseModel):
    id: str
    label: str
    weight: float
    value: float
    passed: bool
    detail: str
    suggestion: str | None


class ResumeAnalysisOut(BaseModel):
    analysis_id: int
    quality_score: Decimal | None
    ats_score: Decimal | None
    feedback_text: str | None
    quality_checks: list[ScoreCheck]
    ats_checks: list[ScoreCheck]
    disclaimer: str
    created_at: datetime


class ResumeSummary(BaseModel):
    """One row in the list of uploaded versions."""

    model_config = ConfigDict(from_attributes=True)

    resume_id: int
    version_no: int
    original_filename: str | None
    parse_status: ParseStatus
    uploaded_at: datetime
    quality_score: Decimal | None = None
    ats_score: Decimal | None = None


class ResumeDetail(ResumeSummary):
    # The parser's output (without the raw text), plus "verified" once reviewed.
    parsed_data: dict | None
    analysis: ResumeAnalysisOut | None = None


class ProfileChanges(BaseModel):
    """What saving a verified resume added to the profile."""

    skills_added: int
    projects_added: int
    experiences_added: int
    certifications_added: int
    achievements_added: int
    filled_in: list[str]  # profile fields that were empty and are now set, e.g. ["CGPA"]


class VerifyResult(BaseModel):
    resume: ResumeDetail
    changes: ProfileChanges
