"""Jobs as students see them (DFD 6.0): open jobs, the eligibility gate, the match
score with its explanation, and applying.

Every time a student opens the job list or a job, their results are recomputed
from the current profile and saved in job_match_results, so a profile change
(new skill, new project, verified resume) shows up straight away.
"""

from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_student
from app.db.session import get_db
from app.insights.explain import factor_breakdown, why_this_job_matches
from app.models import Application, ApplicationStatus, Job, JobMatchResult, JobStatus, RequirementType, StudentProfile
from app.schemas.job import ApplicationBrief, ApplicationOut, MatchOut, StudentJobCard, StudentJobDetail
from app.services.jobs import job_out, skill_names
from app.services.matching import refresh_match
from app.services.notifications import notify_application_submitted

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _application(student: StudentProfile, job_id: int) -> Application | None:
    return next((a for a in student.applications if a.job_id == job_id), None)


def _brief(application: Application | None) -> ApplicationBrief | None:
    if application is None:
        return None
    return ApplicationBrief(
        application_id=application.application_id, status=application.status, applied_at=application.applied_at
    )


def _match_out(result: JobMatchResult) -> MatchOut:
    return MatchOut(
        is_eligible=result.is_eligible,
        ineligibility_reasons=result.ineligibility_reasons or [],
        overall_score=result.overall_score,
        matched_skills=result.matched_skills or [],
        partial_skills=result.partial_skills or [],
        missing_skills=result.missing_skills or [],
        explanation=result.explanation,
        weights_version=result.weights_version,
        computed_at=result.computed_at,
    )


def _why_not_apply(job: Job, result: JobMatchResult, application: Application | None) -> str | None:
    """None if the student may apply now, otherwise the reason shown next to the button."""
    if application is not None and application.status != ApplicationStatus.WITHDRAWN:
        return "You have already applied"
    if job.status != JobStatus.OPEN:
        return "This job is not open for applications"
    if job.application_deadline and job.application_deadline < date.today():
        return "The application deadline has passed"
    if not result.is_eligible:
        return "You do not meet the eligibility criteria"
    return None


def _visible_job(db: Session, student: StudentProfile, job_id: int) -> Job:
    """Open jobs, plus closed ones the student applied to (so they can still read them)."""
    job = db.get(Job, job_id)
    if job is None or (job.status != JobStatus.OPEN and _application(student, job_id) is None):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.get("", response_model=list[StudentJobCard])
def list_jobs(student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)) -> list[StudentJobCard]:
    """Open jobs: eligible ones first, ranked by match score; ineligible ones after, with reasons."""
    cards = []
    for job in db.scalars(select(Job).where(Job.status == JobStatus.OPEN).order_by(Job.created_at.desc())):
        result = refresh_match(db, student, job)
        cards.append(
            StudentJobCard(
                job_id=job.job_id,
                title=job.title,
                company_name=job.company.name,
                location=job.location,
                ctc_lpa=job.ctc_lpa,
                application_deadline=job.application_deadline,
                required_skills=skill_names(job, RequirementType.REQUIRED),
                is_eligible=result.is_eligible,
                ineligibility_reasons=result.ineligibility_reasons or [],
                match_score=result.overall_score,
                matched_count=len(result.matched_skills or []),
                partial_count=len(result.partial_skills or []),
                missing_count=len(result.missing_skills or []),
                factors=factor_breakdown(result.explanation["components"]) if result.explanation else [],
                application=_brief(_application(student, job.job_id)),
            )
        )
    db.commit()
    cards.sort(key=lambda c: (not c.is_eligible, -(c.match_score or 0)))
    return cards


@router.get("/{job_id}", response_model=StudentJobDetail)
def get_job(
    job_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> StudentJobDetail:
    """One job with the full explanation of the student's match."""
    job = _visible_job(db, student, job_id)
    result = refresh_match(db, student, job)
    db.commit()
    application = _application(student, job_id)
    reason = _why_not_apply(job, result, application)
    return StudentJobDetail(
        job=job_out(job), match=_match_out(result), application=_brief(application),
        can_apply=reason is None, cannot_apply_reason=reason,
        why_match=why_this_job_matches(result.explanation["components"]) if result.explanation else None,
    )


@router.post("/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def apply(job_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)) -> ApplicationOut:
    """Apply to a job. The gate is checked again here, and the match result at this moment
    is frozen as the application's snapshot (what the recruiter will see)."""
    job = _visible_job(db, student, job_id)
    result = refresh_match(db, student, job)
    application = _application(student, job_id)
    reason = _why_not_apply(job, result, application)
    if reason:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=reason)

    newest_resume = max(student.resumes, key=lambda r: r.version_no, default=None)
    if application is None:  # first time
        application = Application(job_id=job.job_id, student_id=student.student_id)
        db.add(application)
    # A withdrawn application is reopened (one application per student and job).
    application.status = ApplicationStatus.APPLIED
    application.applied_at = datetime.now(UTC)
    application.resume_id = newest_resume.resume_id if newest_resume else None
    application.match_id = result.match_id
    db.flush()
    notify_application_submitted(db, application)
    db.commit()
    return application_out(application)


def application_out(application: Application) -> ApplicationOut:
    return ApplicationOut(
        application_id=application.application_id,
        job_id=application.job_id,
        job_title=application.job.title,
        company_name=application.job.company.name,
        status=application.status,
        applied_at=application.applied_at,
        match_score=application.match.overall_score if application.match else None,
    )
