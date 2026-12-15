"""The eligibility gate: hard rules checked before any match score.

A student who fails any rule is "not eligible" for the job, with a reason the
student can read. The match score (module 7, app/matching) is only ever
computed for eligible students.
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

    # An empty department list means the job is open to every department.
    allowed = {dept.department_id for dept in job.eligible_departments}
    if allowed and student.department_id not in allowed:
        codes = ", ".join(dept.code for dept in job.eligible_departments)
        reasons.append(f"Only for {codes} students" if student.department_id else "Department missing from profile")

    if job.eligible_grad_year is not None and student.graduation_year != job.eligible_grad_year:
        reasons.append(f"Only for the {job.eligible_grad_year} batch")

    return reasons
