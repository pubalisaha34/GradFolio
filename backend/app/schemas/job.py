"""Request and response shapes for jobs, match results and applications."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ApplicationStatus, JobStatus
from app.schemas.insights import MatchFactor, WhyMatch
from app.schemas.student import DepartmentOut, ORMModel

# Statuses a recruiter may set. "pending_approval" is reserved for a placement-cell approval step.
RecruiterJobStatus = Literal["draft", "open", "closed"]


def _clean_list(values: list[str]) -> list[str]:
    """Trim entries, drop empty ones and duplicates (ignoring case), keep the order."""
    seen: set[str] = set()
    cleaned = []
    for value in values:
        value = " ".join(value.split())
        if value and value.lower() not in seen:
            seen.add(value.lower())
            cleaned.append(value)
    return cleaned


# --- Recruiter: create and edit a job ------------------------------------------


class JobIn(BaseModel):
    """Everything a recruiter fills in when posting a job. PUT sends the whole form again."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    location: str | None = Field(default=None, max_length=120)
    ctc_lpa: Decimal | None = Field(default=None, ge=0, le=9999, decimal_places=2)
    application_deadline: date | None = None
    status: RecruiterJobStatus = "draft"

    # Skills (normalised through the skill taxonomy when saved: "ReactJS" -> "React").
    required_skills: list[str] = Field(default_factory=list, max_length=40)
    preferred_skills: list[str] = Field(default_factory=list, max_length=40)

    # Eligibility: the hard gate. Empty means "no rule".
    min_cgpa: Decimal | None = Field(default=None, ge=0, le=10, decimal_places=2)
    max_active_backlogs: int | None = Field(default=None, ge=0, le=50)
    eligible_grad_year: int | None = Field(default=None, ge=2000, le=2100)
    eligible_department_ids: list[int] = Field(default_factory=list)  # empty = all departments

    # Used by the match score (not the gate).
    min_experience_months: int | None = Field(default=None, ge=0, le=120)
    preferred_certifications: list[str] = Field(default_factory=list, max_length=20)

    _clean = field_validator("required_skills", "preferred_skills", "preferred_certifications")(_clean_list)


class JobOut(ORMModel):
    job_id: int
    title: str
    description: str | None
    company_name: str
    location: str | None
    ctc_lpa: Decimal | None
    application_deadline: date | None
    status: JobStatus
    required_skills: list[str]
    preferred_skills: list[str]
    min_cgpa: Decimal | None
    max_active_backlogs: int | None
    eligible_grad_year: int | None
    eligible_departments: list[DepartmentOut]
    min_experience_months: int | None
    preferred_certifications: list[str]
    created_at: datetime


class RecruiterJobOut(JobOut):
    applicant_count: int


class SkillSuggestions(BaseModel):
    """Skills found in a job description (step 6.1), for the recruiter to confirm."""

    skills: list[str]


class DescriptionIn(BaseModel):
    description: str = Field(max_length=20000)


# --- Match results -----------------------------------------------------------


class MatchOut(BaseModel):
    """One student's result for one job: the gate first, then the score and why."""

    is_eligible: bool
    ineligibility_reasons: list[str]
    overall_score: Decimal | None  # empty when not eligible
    matched_skills: list[dict] = []
    partial_skills: list[dict] = []
    missing_skills: list[dict] = []
    explanation: dict | None = None  # components, relevant projects, suggestions, method
    weights_version: str | None = None
    computed_at: datetime | None = None


class ApplicationBrief(BaseModel):
    application_id: int
    status: ApplicationStatus
    applied_at: datetime


class StudentJobCard(BaseModel):
    job_id: int
    title: str
    company_name: str
    location: str | None
    ctc_lpa: Decimal | None
    application_deadline: date | None
    required_skills: list[str]
    is_eligible: bool
    ineligibility_reasons: list[str]
    match_score: Decimal | None
    matched_count: int
    partial_count: int
    missing_count: int
    factors: list[MatchFactor] = []  # points each factor adds to the match score (eligible jobs only)
    application: ApplicationBrief | None


class StudentJobDetail(BaseModel):
    job: JobOut
    match: MatchOut
    application: ApplicationBrief | None
    can_apply: bool
    cannot_apply_reason: str | None
    why_match: WhyMatch | None = None  # "Why this job matches", for eligible students


# --- Applications ------------------------------------------------------------


class ApplicationOut(BaseModel):
    application_id: int
    job_id: int
    job_title: str
    company_name: str
    status: ApplicationStatus
    applied_at: datetime
    # The match score frozen when the student applied (what the recruiter sees).
    match_score: Decimal | None
