"""Response shapes for the placement analytics page (FR-P6)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.placement import DepartmentReportRow


class AnalyticsSummary(BaseModel):
    students: int
    placed: int
    placement_rate: int  # percent of the cohort with an offer they have not declined
    students_applied: int
    average_best_readiness: int | None  # average of each student's best domain score
    at_risk: int


class DomainReadinessRow(BaseModel):
    slug: str
    name: str
    average_score: float
    strong_students: int  # students with "Strong evidence" (70+) in this domain
    best_fit_students: int  # students for whom this is the highest-scoring domain


class SkillGapRow(BaseModel):
    skill: str
    jobs: int  # published jobs asking for the skill (required or preferred)
    required_in: int
    jobs_percent: int
    students: int  # students in the cohort who list the skill
    students_percent: int
    gap: int  # jobs_percent - students_percent


class SkillsGap(BaseModel):
    jobs_considered: int
    students_considered: int
    in_demand: list[SkillGapRow]
    common: list[SkillGapRow]


class DriveFunnel(BaseModel):
    drive_id: int | None  # None for the "All drives" row
    title: str
    company_name: str | None
    eligible: int
    applied: int
    shortlisted: int
    interviewed: int
    offered: int


class AtRiskStudent(BaseModel):
    student_id: int
    full_name: str
    email: str
    roll_number: str | None
    department_code: str | None
    graduation_year: int | None
    cgpa: float | None
    best_domain: str | None
    best_readiness: int
    applications: int
    reasons: list[str]
    last_nudged_at: datetime | None


class PlacementAnalytics(BaseModel):
    cohort: str  # e.g. "IT, batch 2026"
    generated_at: datetime
    low_readiness_threshold: int
    summary: AnalyticsSummary
    departments: list[DepartmentReportRow]
    readiness: list[DomainReadinessRow]
    skills: SkillsGap
    funnels: list[DriveFunnel]
    at_risk: list[AtRiskStudent]


class NudgeIn(BaseModel):
    student_ids: list[int] = Field(min_length=1, max_length=500)
    # Optional text in place of the suggested message.
    message: str | None = Field(default=None, max_length=500)


class NudgeOut(BaseModel):
    notified: int
