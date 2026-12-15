"""The database side of job matching: build the engine's inputs and store its results.

    refresh_match(db, student, job)   run the eligibility gate and (if eligible) the match
                                      engine, and save the result in job_match_results

Storage rule: there is one "live" result per (student, job), refreshed every time it
is computed. Once the student applies, that row becomes the application's snapshot
(applications.match_id) and is never changed again; the next refresh writes a new row.
That keeps what the recruiter saw at application time auditable.
"""

import re
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.matching.engine import ExperienceInfo, JobInfo, MatchOutcome, ProjectInfo, StudentInfo, compute_match
from app.matching.taxonomy import StudentSkill
from app.models import Application, Job, JobMatchResult, RequirementType, StudentProfile
from app.resume.skills import normalise_skill
from app.services.eligibility import check_eligibility
from app.services.resumes import latest_analysis

_SPLIT = re.compile(r"[,;/|•\n]+")


def split_tech_stack(text: str | None) -> list[tuple[str, str]]:
    """'ReactJS, Node / MongoDB' -> [('React', 'ReactJS'), ('Node.js', 'Node'), ('MongoDB', 'MongoDB')]."""
    pairs = []
    for raw in _SPLIT.split(text or ""):
        raw = raw.strip()
        if raw:
            pairs.append((normalise_skill(raw)[0], raw))
    return pairs


def build_student_info(student: StudentProfile) -> StudentInfo:
    """Collect the student's verified profile evidence in the shape the engine expects."""
    skills = [StudentSkill(name=s.canonical_name, source="profile skills") for s in student.skills]
    projects = []
    for project in student.projects:
        names = {s.canonical_name: None for s in project.skills}
        for name, written in split_tech_stack(project.tech_stack):
            names.setdefault(name, written)
        for name, written in names.items():
            skills.append(StudentSkill(name=name, source=f"project '{project.title}'", written_as=written))
        projects.append(
            ProjectInfo(title=project.title, description=project.description,
                        tech_stack=project.tech_stack, skills=list(names))
        )
    analysis = latest_analysis(student)
    return StudentInfo(
        skills=skills,
        projects=projects,
        experiences=[
            ExperienceInfo(e.organization, e.role_title, e.start_date, e.end_date) for e in student.experiences
        ],
        certifications=[f"{c.name} ({c.issuer})" if c.issuer else c.name for c in student.certifications],
        cgpa=float(student.cgpa) if student.cgpa is not None else None,
        resume_quality=float(analysis.quality_score) if analysis and analysis.quality_score is not None else None,
    )


def build_job_info(job: Job) -> JobInfo:
    required = [r.skill.canonical_name for r in job.requirements if r.requirement_type == RequirementType.REQUIRED]
    preferred = [r.skill.canonical_name for r in job.requirements if r.requirement_type == RequirementType.PREFERRED]
    return JobInfo(
        title=job.title,
        description=job.description,
        required_skills=required,
        preferred_skills=preferred,
        min_experience_months=job.min_experience_months,
        preferred_certifications=list(job.preferred_certifications or []),
    )


def latest_result(db: Session, student_id: int, job_id: int) -> JobMatchResult | None:
    return db.scalar(
        select(JobMatchResult)
        .where(JobMatchResult.student_id == student_id, JobMatchResult.job_id == job_id)
        .order_by(JobMatchResult.match_id.desc())
        .limit(1)
    )


def _is_snapshot(db: Session, result: JobMatchResult) -> bool:
    """True when an application already points at this result (so it must not change)."""
    return db.scalar(select(Application.application_id).where(Application.match_id == result.match_id)) is not None


def refresh_match(db: Session, student: StudentProfile, job: Job) -> JobMatchResult:
    """Gate, then score, then save. The caller commits."""
    reasons = check_eligibility(student, job)
    outcome: MatchOutcome | None = None
    if not reasons:  # ineligible students are recorded with their reasons and never scored
        outcome = compute_match(build_student_info(student), build_job_info(job))

    result = latest_result(db, student.student_id, job.job_id)
    if result is None or _is_snapshot(db, result):
        result = JobMatchResult(student_id=student.student_id, job_id=job.job_id)
        db.add(result)

    newest_resume = max(student.resumes, key=lambda r: r.version_no, default=None)
    result.resume_id = newest_resume.resume_id if newest_resume else None
    result.is_eligible = not reasons
    result.ineligibility_reasons = reasons
    result.overall_score = Decimal(str(outcome.score)) if outcome else None
    result.matched_skills = outcome.matched_skills if outcome else None
    result.partial_skills = outcome.partial_skills if outcome else None
    result.missing_skills = outcome.missing_skills if outcome else None
    result.explanation = outcome.explanation() if outcome else None
    result.weights_version = outcome.weights_version if outcome else None
    result.computed_at = datetime.now(UTC)
    db.flush()
    return result
