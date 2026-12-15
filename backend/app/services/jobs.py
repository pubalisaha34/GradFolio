"""Job posting helpers shared by the recruiter and student routes."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department, Job, JobRequirement, JobStatus, RequirementType
from app.schemas.job import JobIn, JobOut
from app.services.skills import get_or_create_skills


def skill_names(job: Job, kind: RequirementType) -> list[str]:
    return [r.skill.canonical_name for r in job.requirements if r.requirement_type == kind]


def job_out(job: Job) -> dict:
    """The public view of a job, as a dict ready for JobOut (and its subclasses)."""
    return JobOut(
        job_id=job.job_id,
        title=job.title,
        description=job.description,
        company_name=job.company.name,
        location=job.location,
        ctc_lpa=job.ctc_lpa,
        application_deadline=job.application_deadline,
        status=job.status,
        required_skills=skill_names(job, RequirementType.REQUIRED),
        preferred_skills=skill_names(job, RequirementType.PREFERRED),
        min_cgpa=job.min_cgpa,
        max_active_backlogs=job.max_active_backlogs,
        eligible_grad_year=job.eligible_grad_year,
        eligible_departments=job.eligible_departments,
        min_experience_months=job.min_experience_months,
        preferred_certifications=list(job.preferred_certifications or []),
        created_at=job.created_at,
    ).model_dump()


def apply_job_form(db: Session, job: Job, data: JobIn) -> None:
    """Copy the recruiter's form onto the job (used for both create and edit).

    Skills go through the skill taxonomy, so "ReactJS" and "React.js" are stored as the
    one skill "React". A skill listed as both required and preferred stays required.
    """
    departments = []
    if data.eligible_department_ids:
        departments = list(db.scalars(select(Department).where(Department.department_id.in_(data.eligible_department_ids))))
        if len(departments) != len(set(data.eligible_department_ids)):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unknown department")

    for field in (
        "title", "description", "location", "ctc_lpa", "application_deadline", "min_cgpa",
        "max_active_backlogs", "eligible_grad_year", "min_experience_months",
    ):
        setattr(job, field, getattr(data, field))
    job.preferred_certifications = data.preferred_certifications
    job.status = JobStatus(data.status)
    job.eligible_departments = departments

    required = get_or_create_skills(db, data.required_skills)
    required_ids = {id(skill) for skill in required}
    preferred = [s for s in get_or_create_skills(db, data.preferred_skills) if id(s) not in required_ids]
    # Replacing the list deletes the old requirement rows (cascade "delete-orphan").
    job.requirements = [
        JobRequirement(skill=skill, requirement_type=RequirementType.REQUIRED, is_mandatory=True) for skill in required
    ] + [JobRequirement(skill=skill, requirement_type=RequirementType.PREFERRED) for skill in preferred]
