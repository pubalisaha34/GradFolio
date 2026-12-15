"""Request and response shapes for the student profile and dashboard."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ApplicationStatus


class ORMModel(BaseModel):
    """Base for response models that are read straight from database objects."""

    model_config = ConfigDict(from_attributes=True)


class DepartmentOut(ORMModel):
    department_id: int
    code: str
    name: str


class SkillOut(ORMModel):
    skill_id: int
    canonical_name: str
    category: str | None = None


# --- Projects, experience and certifications ---------------------------------


class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    tech_stack: str | None = Field(default=None, max_length=300)


class ProjectOut(ORMModel, ProjectIn):
    project_id: int


class ExperienceIn(BaseModel):
    organization: str = Field(min_length=1, max_length=200)
    role_title: str = Field(min_length=1, max_length=200)
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def end_after_start(self) -> "ExperienceIn":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        return self


class ExperienceOut(ORMModel, ExperienceIn):
    experience_id: int


class CertificationIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None


class CertificationOut(ORMModel, CertificationIn):
    certification_id: int


# --- The profile itself ------------------------------------------------------


class StudentProfileUpdate(BaseModel):
    """Fields a student may change. Anything left out stays as it is."""

    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    department_id: int | None = None
    roll_number: str | None = Field(default=None, max_length=30)
    cgpa: Decimal | None = Field(default=None, ge=0, le=10, decimal_places=2)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    active_backlogs: int | None = Field(default=None, ge=0, le=50)
    achievements: str | None = None
    # Replaces the whole skill list, e.g. ["Python", "SQL", "React"].
    skills: list[str] | None = Field(default=None, max_length=100)


class StudentProfileOut(ORMModel):
    student_id: int
    full_name: str
    email: str
    department: DepartmentOut | None
    roll_number: str | None
    cgpa: Decimal | None
    graduation_year: int | None
    active_backlogs: int
    achievements: str | None
    skills: list[SkillOut]
    projects: list[ProjectOut]
    experiences: list[ExperienceOut]
    certifications: list[CertificationOut]


class StudentSummary(ORMModel):
    """A short row used in the placement cell's student list."""

    student_id: int
    full_name: str
    email: str
    department_code: str | None
    roll_number: str | None
    cgpa: Decimal | None
    graduation_year: int | None
    active_backlogs: int


# --- Dashboard ---------------------------------------------------------------


class ProfileCompleteness(BaseModel):
    score: int  # 0 to 100
    missing: list[str]  # human-readable items still to fill in


class JobCard(BaseModel):
    job_id: int
    title: str
    company_name: str
    is_eligible: bool
    # Why the student is not eligible (empty when eligible).
    ineligibility_reasons: list[str]
    # Job Match Score from the matching engine (module 7); empty when not eligible.
    match_score: Decimal | None = None


class ApplicationCard(BaseModel):
    application_id: int
    job_title: str
    company_name: str
    status: ApplicationStatus
    applied_at: datetime


class StudentDashboard(BaseModel):
    full_name: str
    department_name: str | None
    graduation_year: int | None
    cgpa: Decimal | None
    profile_completeness: ProfileCompleteness
    # From the newest resume analysis (module 4); None until a resume has been verified.
    resume_quality_score: Decimal | None = None
    ats_score: Decimal | None = None
    active_applications: int
    applications: list[ApplicationCard]
    open_jobs: list[JobCard]
