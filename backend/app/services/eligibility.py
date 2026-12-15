"""The eligibility gate: hard rules checked before any match score.

A student who fails any rule is "not eligible" for the job, with a reason the
student can read. Scoring and ranking (module 7) will only ever look at
eligible students.
"""

from app.models import Job, StudentProfile


def check_eligibility(student: StudentProfile, job: Job) -> list[str]:
    """Return the reasons the student is NOT eligible. An empty list means eligible."""
    reasons: list[str] = []

    if job.min_cgpa is not None:
        if student.cgpa is None:
            reasons.append("CGPA missing from profile")
        elif student.cgpa < job.min_cgpa:
            reasons.append(f"CGPA below {job.min_cgpa}")

    if job.max_active_backlogs is not None and student.active_backlogs > job.max_active_backlogs:
        reasons.append(f"More than {job.max_active_backlogs} active backlogs")

    if job.eligible_grad_year is not None and student.graduation_year != job.eligible_grad_year:
        reasons.append(f"Only for the {job.eligible_grad_year} batch")

    return reasons
