"""Skill-gap roadmap for students: what to learn or build next for a target.

GET /roadmap/targets            open jobs and career domains to choose from
GET /roadmap/jobs/{job_id}      roadmap for one job
GET /roadmap/domains/{slug}     roadmap for one career domain

Each roadmap only looks at the student's own profile; it never ranks or compares
students with each other.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_student
from app.db.session import get_db
from app.insights.service import roadmap_for_domain, roadmap_for_job, roadmap_targets
from app.models import Job, JobStatus, StudentProfile
from app.schemas.insights import Roadmap, RoadmapTargets

router = APIRouter(prefix="/roadmap", tags=["roadmap"])


@router.get("/targets", response_model=RoadmapTargets)
def targets(_student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)) -> dict:
    return roadmap_targets(db)


@router.get("/jobs/{job_id}", response_model=Roadmap)
def job_roadmap(job_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)) -> dict:
    job = db.get(Job, job_id)
    applied = any(a.job_id == job_id for a in student.applications)
    if job is None or (job.status != JobStatus.OPEN and not applied):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return roadmap_for_job(student, job)


@router.get("/domains/{slug}", response_model=Roadmap)
def domain_roadmap(slug: str, student: StudentProfile = Depends(get_current_student)) -> dict:
    plan = roadmap_for_domain(student, slug)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")
    return plan
