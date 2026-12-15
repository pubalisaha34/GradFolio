"""Response shapes for Domain Readiness (module 5)."""

from datetime import datetime

from pydantic import BaseModel


class EvidenceFound(BaseModel):
    source: str  # skills, projects, experience, certifications or achievements
    label: str  # e.g. the project title
    matched: list[str]  # the skills / keywords this evidence shows
    points: float


class CompetencyResult(BaseModel):
    key: str
    name: str
    weight: float
    points: float
    evidence_score: float  # 0 to 1: min(1, points / saturation)
    evidence: list[EvidenceFound]
    missing_skills: list[str]
    next_step: str | None


class DomainResult(BaseModel):
    slug: str
    name: str
    description: str
    score: float  # 0 to 100, indicative
    level: str
    competencies: list[CompetencyResult]
    strengths: list[str]
    gaps: list[str]
    next_steps: list[str]


class DomainReadiness(BaseModel):
    config_version: str
    disclaimer: str
    domains: list[DomainResult]  # highest score first
    resume_id: int | None  # verified resume version used as evidence, if any
    last_saved_at: datetime | None  # when a snapshot was last saved


class AssessmentHistoryItem(BaseModel):
    assessment_id: int
    domain_slug: str
    domain_name: str
    readiness_score: float
    config_version: str
    created_at: datetime


class CompetencyConfig(BaseModel):
    key: str
    name: str
    weight: float
    skills: list[str] = []
    keywords: list[str] = []
    sources: list[str] | None = None


class DomainFramework(BaseModel):
    slug: str
    name: str
    description: str = ""
    competencies: list[CompetencyConfig]


class DomainFrameworks(BaseModel):
    version: str
    evidence_points: dict[str, float]
    saturation_points: float
    domains: list[DomainFramework]
