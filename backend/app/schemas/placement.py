"""Request and response shapes for the placement cell (TPO) screens (FR-P1 to FR-P6)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import ApplicationStatus, DriveStatus, JobStatus, OfferStatus
from app.schemas.student import DepartmentOut, ORMModel, StudentSummary

# --- Students -----------------------------------------------------------------


class StudentRecord(StudentSummary):
    """A row in the placement cell's student list."""

    records_verified: bool
    applications: int
    offers: int
    placed: bool
    best_ctc_lpa: Decimal | None


class StudentRecordUpdate(BaseModel):
    """Academic fields the placement cell can correct, and the verified flag."""

    department_id: int | None = None
    roll_number: str | None = Field(default=None, max_length=30)
    cgpa: Decimal | None = Field(default=None, ge=0, le=10, decimal_places=2)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    active_backlogs: int | None = Field(default=None, ge=0, le=50)
    records_verified: bool | None = None


class StudentApplicationRow(BaseModel):
    application_id: int
    job_title: str
    company_name: str
    status: ApplicationStatus
    applied_at: datetime
    offer_status: OfferStatus | None
    ctc_lpa: Decimal | None


class StudentRecordDetail(StudentRecord):
    department: DepartmentOut | None
    skills: list[str]
    resume_quality_score: Decimal | None
    ats_score: Decimal | None
    application_list: list[StudentApplicationRow]


# --- Companies and recruiters ---------------------------------------------


class RecruiterOut(BaseModel):
    user_id: int
    full_name: str
    email: str
    designation: str | None
    is_active: bool


class CompanyRow(ORMModel):
    company_id: int
    name: str
    industry: str | None
    website: str | None
    location: str | None
    description: str | None
    recruiters: list[RecruiterOut]
    jobs: int
    drives: int
    offers: int


class CompanyIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class RecruiterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    designation: str | None = Field(default=None, max_length=120)


# --- Drives ---------------------------------------------------------------


class DriveIn(BaseModel):
    company_id: int
    title: str = Field(min_length=1, max_length=200)
    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$", examples=["2026-2027"])
    status: DriveStatus = DriveStatus.DRAFT
    drive_date: date | None = None
    venue: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=5000)
    # Institution-level eligibility rules (empty = no rule)
    min_cgpa: Decimal | None = Field(default=None, ge=0, le=10, decimal_places=2)
    max_active_backlogs: int | None = Field(default=None, ge=0, le=50)
    eligible_grad_year: int | None = Field(default=None, ge=2000, le=2100)
    department_ids: list[int] = Field(default_factory=list)  # empty = all departments


class DriveJob(BaseModel):
    job_id: int
    title: str
    status: JobStatus
    applicants: int


class DriveOut(BaseModel):
    drive_id: int
    company_id: int
    company_name: str
    title: str
    academic_year: str
    status: DriveStatus
    drive_date: date | None
    venue: str | None
    notes: str | None
    min_cgpa: Decimal | None
    max_active_backlogs: int | None
    eligible_grad_year: int | None
    departments: list[DepartmentOut]
    eligibility: str  # readable summary
    eligible_students: int
    applied: int
    shortlisted: int
    offers: int
    stage: str  # "Draft", "Applications open", "Interviews", "Offers made" or "Closed"
    jobs: list[DriveJob]


class DriveJobsIn(BaseModel):
    """The complete list of jobs attached to the drive (replaces the old list)."""

    job_ids: list[int]


class AttachableJob(BaseModel):
    job_id: int
    title: str
    company_name: str
    status: JobStatus
    drive_id: int | None


# --- Monitoring -----------------------------------------------------------


class ApplicationMonitorRow(BaseModel):
    application_id: int
    student_id: int
    student_name: str
    department_code: str | None
    job_id: int
    job_title: str
    company_name: str
    drive_title: str | None
    status: ApplicationStatus
    applied_at: datetime
    match_score: Decimal | None
    rounds_passed: int
    offer_status: OfferStatus | None


class PlacementOfferRow(BaseModel):
    offer_id: int
    student_name: str
    department_code: str | None
    company_name: str
    job_title: str
    ctc_lpa: Decimal | None
    joining_date: date | None
    status: OfferStatus
    created_at: datetime


# --- Dashboard and reports ------------------------------------------------


class DepartmentReportRow(BaseModel):
    department_code: str
    department_name: str
    students: int
    placed: int
    placed_percent: int
    offers: int
    highest_ctc_lpa: Decimal | None
    average_ctc_lpa: Decimal | None
    median_ctc_lpa: Decimal | None


class PlacementOverview(BaseModel):
    season: str
    registered_students: int
    departments: int
    active_drives: int
    drives_this_week: int
    offers_made: int
    highest_ctc_lpa: Decimal | None
    jobs_awaiting_approval: int
    oldest_pending_days: int | None
    status_counts: dict[str, int]  # applications per status
    by_department: list[DepartmentReportRow]
    drives: list[DriveOut]
