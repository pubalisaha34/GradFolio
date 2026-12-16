"""Request and response shapes for resume upload, review and scoring."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.models.enums import ParseStatus

# --- What the student sends back from the review screen ----------------------
# These mirror the parser's output (app/resume/parser.py) minus the confidence values.


def _fit(limit: int):
    """Trim spaces and cut text to `limit` characters (the database column size).

    Real resumes sometimes produce a very long "title" (e.g. a whole sentence read as a
    project name). Cutting it is kinder than rejecting the whole review form.
    """

    def fit(value):
        if isinstance(value, str):
            value = value.strip()[:limit]
            return value or None
        return value

    return BeforeValidator(fit)


def Text(limit: int):  # noqa: N802  (used like a type: Text(200))
    return Annotated[str, _fit(limit)]


class VerifiedContact(BaseModel):
    name: Text(120) | None = None
    email: Text(255) | None = None
    phone: Text(30) | None = None
    linkedin: Text(300) | None = None
    github: Text(300) | None = None
    website: Text(300) | None = None


class VerifiedEducation(BaseModel):
    institution: Text(200) | None = None
    degree: Text(200) | None = None
    start_year: int | None = Field(default=None, ge=1980, le=2100)
    end_year: int | None = Field(default=None, ge=1980, le=2100)
    score: float | None = Field(default=None, ge=0, le=100)
    score_type: Literal["cgpa", "percentage"] | None = None


class VerifiedProject(BaseModel):
    title: Text(200)
    description: str | None = None
    tech_stack: Text(300) | None = None


class VerifiedExperience(BaseModel):
    organization: Text(200)
    role_title: Text(200)
    start_date: date | None = None
    end_date: date | None = None
    # Not stored in the experiences table, but used by the quality checks.
    description: str | None = None


class VerifiedCertification(BaseModel):
    name: Text(200)
    issuer: Text(200) | None = None
    issue_date: date | None = None


class VerifiedResume(BaseModel):
    """The parsed resume after the student has checked and corrected it."""

    contact: VerifiedContact = VerifiedContact()
    summary: str | None = None
    education: list[VerifiedEducation] = Field(default=[], max_length=20)
    skills: list[str] = Field(default=[], max_length=300)
    projects: list[VerifiedProject] = Field(default=[], max_length=30)
    experience: list[VerifiedExperience] = Field(default=[], max_length=30)
    certifications: list[VerifiedCertification] = Field(default=[], max_length=50)
    achievements: list[str] = Field(default=[], max_length=100)


# --- Responses ---------------------------------------------------------------


class ScoreCheck(BaseModel):
    id: str
    label: str
    weight: float
    value: float
    passed: bool
    detail: str
    suggestion: str | None


class BulletIssue(BaseModel):
    id: str  # weak_start, tense, no_action_verb, no_number, no_result, too_short, too_long, filler, passive, first_person
    message: str


class BulletFeedback(BaseModel):
    """Feedback on one bullet point (app/resume/bullets.py)."""

    text: str
    where: str  # e.g. "Project: Gitlytics" or "Summer Intern at Ericsson"
    score: int  # 0 to 100
    verdict: Literal["strong", "good", "weak"]
    issues: list[BulletIssue]
    strengths: list[str]


class BulletSummary(BaseModel):
    total: int = 0
    strong: int = 0
    good: int = 0
    weak: int = 0
    average: float = 0.0
    repeated_verbs: list[str] = []


class ResumeAnalysisOut(BaseModel):
    analysis_id: int
    quality_score: Decimal | None
    ats_score: Decimal | None
    feedback_text: str | None
    quality_checks: list[ScoreCheck]
    ats_checks: list[ScoreCheck]
    # Empty for analyses saved before line-by-line feedback existed.
    bullet_feedback: list[BulletFeedback] = []
    bullet_summary: BulletSummary = BulletSummary()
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
    # Items that an earlier verified resume had put in the profile and the new one no longer has.
    # Items the student added by hand on the profile page are never removed.
    skills_removed: int = 0
    projects_removed: int = 0
    experiences_removed: int = 0
    certifications_removed: int = 0


class VerifyResult(BaseModel):
    resume: ResumeDetail
    changes: ProfileChanges
