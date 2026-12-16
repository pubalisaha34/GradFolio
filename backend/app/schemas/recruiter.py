"""Request and response shapes for the recruiter screens (FR-R1, FR-R3 to FR-R6)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import ApplicationStatus, JobStatus, OfferStatus, RoundResult
from app.schemas.student import ORMModel


class CompanyProfile(ORMModel):
    company_id: int
    name: str
    industry: str | None
    website: str | None
    description: str | None
    location: str | None


class CompanyProfileUpdate(BaseModel):
    """Fields the recruiter may change. The company name is managed by the placement cell."""

    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    location: str | None = Field(default=None, max_length=200)


class RecruiterJob(BaseModel):
    """One of the company's jobs with its applicant counts (job editing lives elsewhere)."""

    job_id: int
    title: str
    status: JobStatus
    drive_title: str | None
    eligibility: str  # readable summary, e.g. "CGPA ≥ 7.0 · no active backlogs · batch 2026"
    applicants: int
    shortlisted: int
    offers: int


class RecruiterOverview(BaseModel):
    company_name: str
    open_jobs: int
    applicants: int
    shortlisted: int
    upcoming_rounds: int
    offers_extended: int
    offers_accepted: int
    jobs: list[RecruiterJob]


class ApplicantRow(BaseModel):
    """One applicant in a job's ranked list."""

    application_id: int
    student_id: int
    full_name: str
    department_code: str | None
    graduation_year: int | None
    cgpa: Decimal | None
    status: ApplicationStatus
    applied_at: datetime
    is_eligible: bool
    ineligibility_reasons: list[str]
    # From the matching engine; empty until a match result exists for this student and job.
    match_score: Decimal | None
    rank: int | None
    percentile: int | None
    matched_skills: list[str]
    missing_skills: list[str]
    required_skills_matched: int
    required_skills_total: int
    has_offer: bool
    skills: list[str] = []  # skills on the student's profile, for the skills filter


class ApplicantList(BaseModel):
    job_id: int
    job_title: str
    company_name: str
    eligibility: str
    total: int
    eligible: int
    ineligible: int
    scored: int  # eligible applicants that have a match score
    # Applicants after the skills filter and name search; ranks are always from the whole pool.
    shown: int
    skill_counts: list["SkillCount"]  # every skill among the applicants, most common first
    applicants: list[ApplicantRow]  # ranked first, then unscored, then ineligible


class SkillCount(BaseModel):
    skill: str
    count: int


class Readiness(BaseModel):
    """The applicant's readiness for the domain the job belongs to (inferred from its skills)."""

    slug: str
    name: str
    score: float
    level: str


class WhyMatches(BaseModel):
    """Plain-language reasons behind the match score."""

    summary: str
    strengths: list[str]
    concerns: list[str]


class FunnelStage(BaseModel):
    key: str
    label: str
    count: int  # applicants who reached at least this stage
    conversion: int | None  # percent of the previous stage; None for the first


class HiringFunnel(BaseModel):
    job_id: int
    job_title: str
    stages: list[FunnelStage]
    withdrawn: int
    rejected: int


class ApplicantDetail(ApplicantRow):
    """Everything the "why this score" panel and the compare view show."""

    email: str
    active_backlogs: int
    partial_skills: list[str]
    score_parts: list["ScorePart"]  # e.g. Skills 88, Projects 81 (from the matching engine's explanation)
    resume_quality_score: Decimal | None
    ats_score: Decimal | None
    projects: list[str]
    relevant_projects: list[str]  # projects the matching engine found relevant to this job
    readiness: Readiness | None
    why: WhyMatches
    experiences: list[str]
    certifications: list[str]
    rounds: list["RoundResultOut"]


class ScorePart(BaseModel):
    label: str
    score: float
    weight: float | None = None


class StatusUpdate(BaseModel):
    status: ApplicationStatus


# --- Interview rounds ---------------------------------------------------------


class RoundIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    scheduled_at: datetime | None = None


class RoundResultOut(BaseModel):
    round_id: int
    round_no: int
    name: str
    result: RoundResult


class RoundCandidate(BaseModel):
    application_id: int
    full_name: str
    department_code: str | None
    result: RoundResult


class RoundOut(BaseModel):
    round_id: int
    job_id: int
    job_title: str
    round_no: int
    name: str
    scheduled_at: datetime | None
    candidates: list[RoundCandidate]


class RoundResultIn(BaseModel):
    """Add an application to a round, or record its result."""

    application_id: int
    result: RoundResult = RoundResult.SCHEDULED


# --- Offers ---------------------------------------------------------------


class OfferIn(BaseModel):
    ctc_lpa: Decimal | None = Field(default=None, ge=0, le=9999, decimal_places=2)
    joining_date: date | None = None


class OfferUpdate(OfferIn):
    status: OfferStatus | None = None


class OfferOut(BaseModel):
    offer_id: int
    application_id: int
    student_name: str
    department_code: str | None
    job_title: str
    company_name: str
    ctc_lpa: Decimal | None
    joining_date: date | None
    status: OfferStatus
    created_at: datetime


# ApplicantDetail refers to RoundResultOut, which is defined further down.
ApplicantDetail.model_rebuild()
ApplicantList.model_rebuild()
