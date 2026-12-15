"""Recruiter job postings (module 6, DFD step 6.1): create, list, read, edit, delete.

A recruiter works with the jobs of their own company. The ranked applicant list
for a job is a separate screen (not in this file).
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import Application, Job, JobStatus, RecruiterProfile, Role, User
from app.resume.entities import skills_mentioned
from app.schemas.job import DescriptionIn, JobIn, RecruiterJobOut, SkillSuggestions
from app.services.jobs import apply_job_form, job_out
from app.services.notifications import notify_job_opened

router = APIRouter(prefix="/recruiter/jobs", tags=["recruiter jobs"])


def get_recruiter(user: User = Depends(require_roles(Role.RECRUITER))) -> RecruiterProfile:
    """The logged-in recruiter's profile (it links them to their company)."""
    if user.recruiter_profile is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your recruiter account is not linked to a company yet. Ask the administrator.",
        )
    return user.recruiter_profile


def _applicant_count(db: Session, job_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Application).where(Application.job_id == job_id)) or 0


def _out(db: Session, job: Job) -> dict:
    return {**job_out(job), "applicant_count": _applicant_count(db, job.job_id)}


def _own_job(db: Session, recruiter: RecruiterProfile, job_id: int) -> Job:
    """A job of the recruiter's company; anything else answers 404 (not even "it exists")."""
    job = db.get(Job, job_id)
    if job is None or job.company_id != recruiter.company_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.post("/extract-skills", response_model=SkillSuggestions)
def extract_skills(data: DescriptionIn, _: RecruiterProfile = Depends(get_recruiter)) -> SkillSuggestions:
    """Job description processing (6.1): suggest the known skills mentioned in a description."""
    return SkillSuggestions(skills=sorted(skills_mentioned(data.description)))


@router.get("", response_model=list[RecruiterJobOut])
def list_jobs(recruiter: RecruiterProfile = Depends(get_recruiter), db: Session = Depends(get_db)) -> list[dict]:
    jobs = db.scalars(select(Job).where(Job.company_id == recruiter.company_id).order_by(Job.created_at.desc()))
    return [_out(db, job) for job in jobs]


@router.post("", response_model=RecruiterJobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    data: JobIn, recruiter: RecruiterProfile = Depends(get_recruiter), db: Session = Depends(get_db)
) -> dict:
    job = Job(company_id=recruiter.company_id, recruiter_id=recruiter.recruiter_id)
    db.add(job)
    apply_job_form(db, job, data)
    db.flush()
    notify_job_opened(db, job)  # only if it was posted as open
    db.commit()
    db.refresh(job)
    return _out(db, job)


@router.get("/{job_id}", response_model=RecruiterJobOut)
def get_job(job_id: int, recruiter: RecruiterProfile = Depends(get_recruiter), db: Session = Depends(get_db)) -> dict:
    return _out(db, _own_job(db, recruiter, job_id))


@router.put("/{job_id}", response_model=RecruiterJobOut)
def update_job(
    job_id: int, data: JobIn, recruiter: RecruiterProfile = Depends(get_recruiter), db: Session = Depends(get_db)
) -> dict:
    """Replace the job's details. Students' match scores are recomputed the next time they look."""
    job = _own_job(db, recruiter, job_id)
    was_open = job.status == JobStatus.OPEN
    apply_job_form(db, job, data)
    db.flush()
    if not was_open:
        notify_job_opened(db, job)  # a draft that has just been opened
    db.commit()
    db.refresh(job)
    return _out(db, job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: int, recruiter: RecruiterProfile = Depends(get_recruiter), db: Session = Depends(get_db)) -> Response:
    """Delete a job nobody has applied to. Jobs with applicants are closed instead, to keep the record."""
    job = _own_job(db, recruiter, job_id)
    if _applicant_count(db, job.job_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Students have applied to this job. Close it instead of deleting it.",
        )
    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
