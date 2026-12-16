"""Response shapes for student insights: why a job matches, and the skill-gap roadmap."""

from typing import Literal

from pydantic import BaseModel


class MatchFactor(BaseModel):
    """One bar of "Why this job matches": points this factor adds to the Job Match Score."""

    id: str
    label: str
    applies: bool  # False when the factor is not used for this job
    score: float | None  # the factor's own score, 0-100
    points: float  # what it adds to the Job Match Score
    max_points: float  # the most it could add (its share of the weights x 100)
    missed_points: float  # max_points - points
    detail: str


class WhyMatch(BaseModel):
    headline: str
    factors: list[MatchFactor]
    strengths: list[str]
    gaps: list[str]


class RoadmapItem(BaseModel):
    name: str
    kind: Literal["skill", "factor", "competency"]
    status: Literal["missing", "partial", "improve"]
    requirement: Literal["required", "preferred"] | None
    points: float  # estimated points this would add (see app/insights/roadmap.py)
    note: str
    topics: list[str]
    project: str | None


class RoadmapMilestone(BaseModel):
    step: int
    title: str
    why: str
    tip: str | None
    points: float
    items: list[RoadmapItem]


class Roadmap(BaseModel):
    target_type: Literal["job", "domain"]
    target_id: str
    target_name: str
    target_detail: str
    score_label: str
    score: float | None  # None when the student is not eligible for the job
    potential_score: float | None
    eligible: bool
    blockers: list[str]  # eligibility reasons, for a job
    strengths: list[str]  # skills or evidence already shown
    milestones: list[RoadmapMilestone]
    disclaimer: str


class RoadmapJobTarget(BaseModel):
    job_id: int
    title: str
    company_name: str


class RoadmapDomainTarget(BaseModel):
    slug: str
    name: str


class RoadmapTargets(BaseModel):
    jobs: list[RoadmapJobTarget]
    domains: list[RoadmapDomainTarget]
