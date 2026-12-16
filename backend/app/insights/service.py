"""Database side of the skill-gap roadmap: build the inputs for one student and target.

Nothing is saved: a roadmap is worked out from the current profile every time it is
opened, so it always reflects the latest skills, projects and resume.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.engine import load_frameworks
from app.domains.service import current_readiness
from app.insights.roadmap import domain_roadmap, job_roadmap
from app.matching.engine import compute_match, load_config
from app.models import Job, JobStatus, StudentProfile
from app.services.eligibility import check_eligibility
from app.services.matching import build_job_info, build_student_info


def roadmap_for_job(student: StudentProfile, job: Job) -> dict:
    """The roadmap for one job. It is built even when the student is not eligible yet,
    because the skill gaps are still useful; the eligibility reasons come first."""
    reasons = check_eligibility(student, job)
    job_info = build_job_info(job)
    outcome = compute_match(build_student_info(student), job_info)
    plan = job_roadmap(
        score=outcome.score,
        eligible=not reasons,
        ineligibility_reasons=reasons,
        matched=outcome.matched_skills,
        partial=outcome.partial_skills,
        missing=outcome.missing_skills,
        components=outcome.components,
        required_skills=job_info.required_skills,
        preferred_certifications=job_info.preferred_certifications,
        skills_config=load_config()["skills"],
    )
    return {"target_type": "job", "target_id": str(job.job_id), "target_name": job.title,
            "target_detail": job.company.name, "score_label": "Job Match Score", **plan}


def roadmap_for_domain(student: StudentProfile, slug: str) -> dict | None:
    """The roadmap for one career domain, or None if there is no such domain."""
    result, _resume_id = current_readiness(student)
    domain = next((d for d in result["domains"] if d["slug"] == slug), None)
    if domain is None:
        return None
    return {"target_type": "domain", "target_id": slug, "target_name": domain["name"],
            "target_detail": domain["description"], "score_label": "Domain readiness", **domain_roadmap(domain)}


def roadmap_targets(db: Session) -> dict:
    """What a student can build a roadmap for: open jobs and the career domains."""
    jobs = db.scalars(select(Job).where(Job.status == JobStatus.OPEN).order_by(Job.created_at.desc()))
    return {
        "jobs": [{"job_id": j.job_id, "title": j.title, "company_name": j.company.name} for j in jobs],
        "domains": [{"slug": d["slug"], "name": d["name"]} for d in load_frameworks()["domains"]],
    }
