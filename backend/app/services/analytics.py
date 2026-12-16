"""Placement analytics for the placement cell (FR-P6): placement rate, readiness by
domain, the gap between the skills jobs ask for and the skills students have, a
funnel for each placement drive, and the list of students at risk of not being placed.

Everything is computed from the database on request, for the cohort the placement
cell picks (one department, one batch, or both). Nothing here writes to the database.

Readiness is the same Domain Readiness score the student sees on their own page,
computed from their current verified evidence (app/domains), so the two never disagree.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.domains.engine import load_frameworks
from app.domains.service import current_readiness
from app.models import (
    Application,
    ApplicationStatus,
    Department,
    DriveStatus,
    Job,
    JobStatus,
    Notification,
    PlacementDrive,
    RequirementType,
    StudentProfile,
)
from app.services.placement import check_drive_eligibility, department_stats, placed_offers

# A student whose best domain is below this is "Early stage" everywhere (see the levels
# in app/domains/frameworks.json) and is flagged as at risk.
LOW_READINESS = 40
# Domain readiness at or above this counts as "Strong evidence".
STRONG_READINESS = 70
# The in-app notification type used for nudges from the placement cell.
NUDGE_TYPE = "placement_nudge"  # NotificationType.PLACEMENT_NUDGE

# Jobs that have been published to students count towards skill demand.
_PUBLISHED_JOBS = (JobStatus.OPEN, JobStatus.CLOSED)
_SHORTLISTED = {ApplicationStatus.SHORTLISTED, ApplicationStatus.INTERVIEWING, ApplicationStatus.SELECTED}
_INTERVIEWED = {ApplicationStatus.INTERVIEWING, ApplicationStatus.SELECTED}


@dataclass
class Cohort:
    """The students the placement cell is looking at, and how they were chosen."""

    department: Department | None
    graduation_year: int | None
    students: list[StudentProfile]
    # {student_id: [{"slug", "name", "score"}, ...]} highest score first.
    readiness: dict[int, list[dict]] = field(default_factory=dict)

    @property
    def label(self) -> str:
        parts = [self.department.code if self.department else "All departments"]
        parts.append(f"batch {self.graduation_year}" if self.graduation_year else "all batches")
        return ", ".join(parts)

    def best_readiness(self, student: StudentProfile) -> dict | None:
        domains = self.readiness.get(student.student_id) or []
        return domains[0] if domains else None


def load_cohort(db: Session, department_id: int | None = None, graduation_year: int | None = None) -> Cohort:
    """Load the students of one department and/or batch, with their readiness."""
    query = (
        select(StudentProfile)
        .options(
            selectinload(StudentProfile.skills),
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.experiences),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.resumes),
            selectinload(StudentProfile.department),
            selectinload(StudentProfile.applications).selectinload(Application.offer),
            selectinload(StudentProfile.applications).selectinload(Application.rounds),
        )
        .order_by(StudentProfile.full_name)
    )
    if department_id is not None:
        query = query.where(StudentProfile.department_id == department_id)
    if graduation_year is not None:
        query = query.where(StudentProfile.graduation_year == graduation_year)
    students = list(db.scalars(query))

    config = load_frameworks()
    readiness = {}
    for student in students:
        result, _ = current_readiness(student, config)
        readiness[student.student_id] = [
            {"slug": d["slug"], "name": d["name"], "score": float(d["score"])} for d in result["domains"]
        ]
    department = db.get(Department, department_id) if department_id is not None else None
    return Cohort(department, graduation_year, students, readiness)


def _percent(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


# --- Summary and departments ----------------------------------------------------


def summary(cohort: Cohort) -> dict:
    students = cohort.students
    placed = sum(1 for s in students if placed_offers(s))
    best = [b["score"] for s in students if (b := cohort.best_readiness(s))]
    applied = sum(1 for s in students if _active_applications(s) or placed_offers(s))
    return {
        "students": len(students),
        "placed": placed,
        "placement_rate": _percent(placed, len(students)),
        "students_applied": applied,
        "average_best_readiness": round(sum(best) / len(best)) if best else None,
    }


def department_rows(db: Session, cohort: Cohort) -> list:
    """Department-wise placement for the cohort's batch (one row if a department is picked)."""
    rows = department_stats(db, cohort.graduation_year)
    if cohort.department is not None:
        rows = [r for r in rows if r.department_id == cohort.department.department_id]
    return rows


# --- Readiness by domain ----------------------------------------------------------


def readiness_by_domain(cohort: Cohort) -> list[dict]:
    """For each domain: the cohort's average readiness, how many students show strong
    evidence, and for how many it is their best-fit domain. Highest average first."""
    scores: dict[str, list[float]] = {}
    names: dict[str, str] = {}
    best_fit: Counter[str] = Counter()
    for student in cohort.students:
        domains = cohort.readiness.get(student.student_id) or []
        for d in domains:
            scores.setdefault(d["slug"], []).append(d["score"])
            names[d["slug"]] = d["name"]
        if domains and domains[0]["score"] > 0:
            best_fit[domains[0]["slug"]] += 1
    rows = [
        {
            "slug": slug,
            "name": names[slug],
            "average_score": round(sum(values) / len(values), 1),
            "strong_students": sum(1 for v in values if v >= STRONG_READINESS),
            "best_fit_students": best_fit[slug],
        }
        for slug, values in scores.items()
    ]
    return sorted(rows, key=lambda r: (-r["average_score"], r["name"]))


# --- Skills gap -------------------------------------------------------------------


def _jobs_for_cohort(db: Session, cohort: Cohort) -> list[Job]:
    """Published jobs the cohort could apply to (department and batch rules allowing)."""
    jobs = db.scalars(
        select(Job)
        .where(Job.status.in_(_PUBLISHED_JOBS))
        .options(selectinload(Job.requirements), selectinload(Job.eligible_departments))
    )
    kept = []
    for job in jobs:
        if cohort.department is not None and job.eligible_departments:
            if cohort.department.department_id not in {d.department_id for d in job.eligible_departments}:
                continue
        if cohort.graduation_year is not None and job.eligible_grad_year not in (None, cohort.graduation_year):
            continue
        kept.append(job)
    return kept


def skills_gap(db: Session, cohort: Cohort, limit: int = 10) -> dict:
    """The skills jobs ask for most, against the share of students who list them.

    `in_demand`: the most requested skills, with the share of jobs asking for each and
    the share of students who have it. A large `gap` means few students have a skill
    many jobs want, which is where training helps most.
    `common`: the skills students list most often, with how many jobs ask for them.
    """
    jobs = _jobs_for_cohort(db, cohort)
    demand: Counter[str] = Counter()
    required: Counter[str] = Counter()
    for job in jobs:
        seen = set()
        for req in job.requirements:
            name = req.skill.canonical_name
            if name in seen:
                continue
            seen.add(name)
            demand[name] += 1
            if req.requirement_type == RequirementType.REQUIRED:
                required[name] += 1

    supply: Counter[str] = Counter()
    for student in cohort.students:
        for name in {s.canonical_name for s in student.skills}:
            supply[name] += 1

    total_jobs, total_students = len(jobs), len(cohort.students)

    def row(name: str) -> dict:
        jobs_percent = _percent(demand[name], total_jobs)
        students_percent = _percent(supply[name], total_students)
        return {
            "skill": name,
            "jobs": demand[name],
            "required_in": required[name],
            "jobs_percent": jobs_percent,
            "students": supply[name],
            "students_percent": students_percent,
            "gap": jobs_percent - students_percent,
        }

    in_demand = sorted(demand, key=lambda n: (-demand[n], -required[n], n))[:limit]
    common = sorted(supply, key=lambda n: (-supply[n], n))[:limit]
    return {
        "jobs_considered": total_jobs,
        "students_considered": total_students,
        "in_demand": [row(n) for n in in_demand],
        "common": [row(n) for n in common],
    }


# --- Drive funnel ---------------------------------------------------------------


def _funnel(students: list[StudentProfile], drives: list[PlacementDrive], jobs_by_drive: dict[int, set[int]]) -> dict:
    """Distinct students at each stage, across the given drives."""
    stages = {"eligible": set(), "applied": set(), "shortlisted": set(), "interviewed": set(), "offered": set()}
    job_ids = set().union(*(jobs_by_drive.get(d.drive_id, set()) for d in drives)) if drives else set()
    for student in students:
        if any(not check_drive_eligibility(student, d) for d in drives):
            stages["eligible"].add(student.student_id)
        for a in student.applications:
            if a.job_id not in job_ids or a.status == ApplicationStatus.WITHDRAWN:
                continue
            stages["applied"].add(student.student_id)
            if a.status in _SHORTLISTED or a.offer is not None:
                stages["shortlisted"].add(student.student_id)
            if a.status in _INTERVIEWED or a.rounds or a.offer is not None:
                stages["interviewed"].add(student.student_id)
            if a.offer is not None:
                stages["offered"].add(student.student_id)
    return {name: len(ids) for name, ids in stages.items()}


def drive_funnels(db: Session, cohort: Cohort, academic_year: str | None = None) -> list[dict]:
    """A funnel per drive that is not a draft, plus "All drives" first.

    Stages count distinct students of the cohort: eligible for the drive, applied to
    one of its jobs, shortlisted, interviewed (in interviews or attended a round), and
    offered (any offer, including ones later declined).
    """
    query = select(PlacementDrive).where(PlacementDrive.status != DriveStatus.DRAFT)
    if academic_year:
        query = query.where(PlacementDrive.academic_year == academic_year)
    drives = list(db.scalars(query.order_by(PlacementDrive.drive_date.is_(None), PlacementDrive.drive_date)))
    jobs_by_drive: dict[int, set[int]] = {}
    for job_id, drive_id in db.execute(select(Job.job_id, Job.drive_id).where(Job.drive_id.is_not(None))):
        jobs_by_drive.setdefault(drive_id, set()).add(job_id)

    rows = [{"drive_id": None, "title": "All drives", "company_name": None, **_funnel(cohort.students, drives, jobs_by_drive)}]
    for drive in drives:
        rows.append({
            "drive_id": drive.drive_id,
            "title": drive.title,
            "company_name": drive.company.name,
            **_funnel(cohort.students, [drive], jobs_by_drive),
        })
    return rows


# --- Students at risk -------------------------------------------------------------


def _active_applications(student: StudentProfile) -> list[Application]:
    """Applications still in the running (not withdrawn, not rejected)."""
    return [
        a for a in student.applications
        if a.status not in (ApplicationStatus.WITHDRAWN, ApplicationStatus.REJECTED)
    ]


def risk_reasons(student: StudentProfile, best: dict | None) -> list[str]:
    """Why an unplaced student needs attention. Empty = not at risk (or already placed)."""
    if placed_offers(student):
        return []
    reasons = []
    submitted = [a for a in student.applications if a.status != ApplicationStatus.WITHDRAWN]
    if not submitted:
        reasons.append("No applications yet")
    elif not _active_applications(student):
        reasons.append("All applications rejected")
    score = best["score"] if best else 0
    if score < LOW_READINESS:
        reasons.append(f"Low readiness ({round(score)}% best domain)")
    return reasons


def last_nudges(db: Session, user_ids: list[int]) -> dict[int, datetime]:
    if not user_ids:
        return {}
    rows = db.execute(
        select(Notification.user_id, func.max(Notification.created_at))
        .where(Notification.type == NUDGE_TYPE, Notification.user_id.in_(user_ids))
        .group_by(Notification.user_id)
    )
    return dict(rows.all())


def students_at_risk(db: Session, cohort: Cohort) -> list[dict]:
    """Unplaced students with low readiness or no live applications, most urgent first."""
    rows = []
    for student in cohort.students:
        best = cohort.best_readiness(student)
        reasons = risk_reasons(student, best)
        if not reasons:
            continue
        rows.append({
            "student": student,
            "best_domain": best["name"] if best and best["score"] > 0 else None,
            "best_readiness": round(best["score"]) if best else 0,
            "applications": sum(1 for a in student.applications if a.status != ApplicationStatus.WITHDRAWN),
            "reasons": reasons,
        })
    nudged = last_nudges(db, [r["student"].user_id for r in rows])
    for r in rows:
        r["last_nudged_at"] = nudged.get(r["student"].user_id)
    # Both problems first, then the lowest readiness.
    return sorted(rows, key=lambda r: (-len(r["reasons"]), r["best_readiness"], r["student"].full_name))
