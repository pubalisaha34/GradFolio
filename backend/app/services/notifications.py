"""In-app notifications: who is told what, and when.

Every event in the placement process that someone should know about calls one of the
`notify_...` functions below. They only add rows to the session; the route that
handled the request commits them together with its own change, so a notification
is never sent for something that was rolled back.

    Event                          Who is notified
    -----------------------------  ------------------------------------------------
    application submitted          the student (confirmation) and the company's recruiters
    application withdrawn          the company's recruiters
    status changed by recruiter    the student (shortlisted, interviewing, selected, rejected)
    interview round scheduled      the student
    interview round result         the student
    offer made                     the student and the placement cell
    new matching job opened        eligible students whose skills match the job, and the placement cell
    placement drive opened         eligible students
    nudge from the placement cell  the students it picked on the analytics page

Only in-app notifications exist for now. Email and push notifications are future
scope: they would be extra "channels" called from `_add`, with the same events.
"""

import enum
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Application,
    ApplicationStatus,
    DriveStatus,
    InterviewRound,
    Job,
    JobStatus,
    Notification,
    Offer,
    PlacementDrive,
    RecruiterProfile,
    RequirementType,
    Role,
    StudentProfile,
    User,
)
from app.services.eligibility import check_eligibility
from app.services.matching import split_tech_stack
from app.services.placement import check_drive_eligibility


class NotificationType(str, enum.Enum):
    APPLICATION_SUBMITTED = "application_submitted"
    NEW_APPLICANT = "new_applicant"
    APPLICATION_WITHDRAWN = "application_withdrawn"
    STATUS_CHANGED = "application_status"
    SHORTLISTED = "shortlisted"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    ROUND_RESULT = "round_result"
    OFFER_MADE = "offer_made"
    JOB_MATCH = "job_match"
    JOB_POSTED = "job_posted"
    OFFER_RECORDED = "offer_recorded"
    DRIVE_CREATED = "drive_created"
    PLACEMENT_NUDGE = "placement_nudge"


# The status-change messages a student sees. "{job}" and "{company}" are filled in.
STATUS_TEXT: dict[ApplicationStatus, tuple[NotificationType, str, str]] = {
    ApplicationStatus.SHORTLISTED: (
        NotificationType.SHORTLISTED,
        "You were shortlisted",
        "You have been shortlisted for {job} at {company}.",
    ),
    ApplicationStatus.INTERVIEWING: (
        NotificationType.STATUS_CHANGED,
        "Moved to interviews",
        "Your interviews for {job} at {company} have started.",
    ),
    ApplicationStatus.SELECTED: (
        NotificationType.STATUS_CHANGED,
        "You were selected",
        "Congratulations! You have been selected for {job} at {company}.",
    ),
    ApplicationStatus.REJECTED: (
        NotificationType.STATUS_CHANGED,
        "Application update",
        "Your application for {job} at {company} was not taken forward.",
    ),
}

STUDENT_APPLICATIONS = "/student/applications"


def _add(db: Session, user_id: int, kind: NotificationType, title: str, message: str, link: str | None) -> Notification:
    notification = Notification(user_id=user_id, type=kind.value, title=title, message=message, link=link)
    db.add(notification)
    return notification


def _recruiter_user_ids(db: Session, company_id: int) -> list[int]:
    return list(db.scalars(select(RecruiterProfile.user_id).where(RecruiterProfile.company_id == company_id)))


def _placement_cell_user_ids(db: Session) -> list[int]:
    return list(db.scalars(select(User.user_id).where(User.role == Role.PLACEMENT_CELL, User.is_active.is_(True))))


def _job_words(application: Application) -> dict[str, str]:
    return {"job": application.job.title, "company": application.job.company.name}


# --- Applications ------------------------------------------------------------


def notify_application_submitted(db: Session, application: Application) -> None:
    job = application.job
    _add(
        db,
        application.student.user_id,
        NotificationType.APPLICATION_SUBMITTED,
        "Application submitted",
        f"Your application for {job.title} at {job.company.name} was received.",
        STUDENT_APPLICATIONS,
    )
    for user_id in _recruiter_user_ids(db, job.company_id):
        _add(
            db,
            user_id,
            NotificationType.NEW_APPLICANT,
            "New applicant",
            f"{application.student.full_name} applied for {job.title}.",
            f"/recruiter/applicants?job={job.job_id}",
        )


def notify_application_withdrawn(db: Session, application: Application) -> None:
    job = application.job
    for user_id in _recruiter_user_ids(db, job.company_id):
        _add(
            db,
            user_id,
            NotificationType.APPLICATION_WITHDRAWN,
            "Application withdrawn",
            f"{application.student.full_name} withdrew their application for {job.title}.",
            f"/recruiter/applicants?job={job.job_id}",
        )


def notify_status_changed(db: Session, application: Application) -> None:
    text = STATUS_TEXT.get(application.status)
    if text is None:
        return
    kind, title, template = text
    _add(db, application.student.user_id, kind, title, template.format(**_job_words(application)), STUDENT_APPLICATIONS)


def notify_interview_scheduled(db: Session, application: Application, interview_round: InterviewRound) -> None:
    when = f" on {interview_round.scheduled_at:%d %b %Y, %H:%M}" if interview_round.scheduled_at else ""
    _add(
        db,
        application.student.user_id,
        NotificationType.INTERVIEW_SCHEDULED,
        "Interview scheduled",
        f"{interview_round.name} for {application.job.title} at {application.job.company.name}{when}.",
        STUDENT_APPLICATIONS,
    )


def notify_round_result(db: Session, application: Application, interview_round: InterviewRound, passed: bool) -> None:
    outcome = "cleared" if passed else "did not clear"
    _add(
        db,
        application.student.user_id,
        NotificationType.ROUND_RESULT,
        "Interview result",
        f"You {outcome} {interview_round.name} for {application.job.title}.",
        STUDENT_APPLICATIONS,
    )


def notify_offer_made(db: Session, offer: Offer) -> None:
    application = offer.application
    ctc = f" ({offer.ctc_lpa} LPA)" if offer.ctc_lpa is not None else ""
    _add(
        db,
        application.student.user_id,
        NotificationType.OFFER_MADE,
        "You have an offer",
        f"You have an offer for {application.job.title} at {application.job.company.name}{ctc}.",
        STUDENT_APPLICATIONS,
    )
    for user_id in _placement_cell_user_ids(db):
        _add(
            db,
            user_id,
            NotificationType.OFFER_RECORDED,
            "Offer made",
            f"{application.job.company.name} made an offer to {application.student.full_name} for {application.job.title}{ctc}.",
            "/placement-cell/applications",
        )


# --- New jobs and drives -----------------------------------------------------


def _student_skill_names(student: StudentProfile) -> set[str]:
    """The student's skills from their profile and their projects' tech stacks (lower case)."""
    names = {s.canonical_name.lower() for s in student.skills}
    for project in student.projects:
        names.update(s.canonical_name.lower() for s in project.skills)
        names.update(name.lower() for name, _ in split_tech_stack(project.tech_stack))
    return names


def matching_skills(student: StudentProfile, job: Job) -> tuple[list[str], int]:
    """The job's required skills (or all its skills, if none are required) that the student has,
    and how many such skills the job lists."""
    wanted = [r.skill.canonical_name for r in job.requirements if r.requirement_type == RequirementType.REQUIRED]
    if not wanted:
        wanted = [r.skill.canonical_name for r in job.requirements]
    held = _student_skill_names(student)
    return [w for w in wanted if w.lower() in held], len(wanted)


def is_matching_job(student: StudentProfile, job: Job) -> bool:
    """A job is worth telling a student about when they are eligible and either have at least
    one of its skills or the job lists no skills at all.

    This is a quick check on purpose: the full match score (app/matching) can need the
    language model, which is too slow to run for every student when a job is posted.
    """
    if check_eligibility(student, job):
        return False
    if job.drive is not None and check_drive_eligibility(student, job.drive):
        return False
    matched, total = matching_skills(student, job)
    return total == 0 or bool(matched)


def _students(db: Session) -> Iterable[StudentProfile]:
    return db.scalars(select(StudentProfile))


def notify_job_opened(db: Session, job: Job) -> int:
    """Tell every matching student about a job that has just opened. Returns how many were told."""
    if job.status != JobStatus.OPEN:
        return 0
    count = 0
    for student in _students(db):
        if not is_matching_job(student, job):
            continue
        matched, total = matching_skills(student, job)
        reason = f" You have {len(matched)} of its {total} key skills." if total else ""
        _add(
            db,
            student.user_id,
            NotificationType.JOB_MATCH,
            "New job matching your profile",
            f"{job.company.name} posted {job.title}.{reason}",
            f"/student/jobs?job={job.job_id}",
        )
        count += 1
    for user_id in _placement_cell_user_ids(db):
        _add(
            db,
            user_id,
            NotificationType.JOB_POSTED,
            "New job posted",
            f"{job.company.name} opened {job.title}. {count} matching student{'' if count == 1 else 's'} notified.",
            "/placement-cell/companies",
        )
    return count


def notify_drive_opened(db: Session, drive: PlacementDrive) -> int:
    """Tell every eligible student about a placement drive that is now active. Returns how many were told."""
    if drive.status != DriveStatus.ACTIVE:
        return 0
    details = [f"on {drive.drive_date:%d %b %Y}" if drive.drive_date else "", f"at {drive.venue}" if drive.venue else ""]
    where = " ".join(d for d in details if d)
    count = 0
    for student in _students(db):
        if check_drive_eligibility(student, drive):
            continue
        _add(
            db,
            student.user_id,
            NotificationType.DRIVE_CREATED,
            "New placement drive",
            f"{drive.company.name}: {drive.title}{' ' + where if where else ''}. You are eligible.",
            "/student/jobs",
        )
        count += 1
    return count


# --- Nudges from the placement cell -------------------------------------------------


def notify_nudge(db: Session, student: StudentProfile, reasons: list[str], message: str | None = None) -> Notification:
    """A reminder from the placement cell to a student who is falling behind.

    Without a custom `message`, the text follows the student's situation: no live
    applications points them to the jobs page, low readiness to their readiness page.
    """
    no_applications = any("application" in r.lower() for r in reasons)
    low_readiness = any("readiness" in r.lower() for r in reasons)
    if no_applications:
        link = "/student/jobs"
        default = "You have no active applications. Have a look at the open jobs that match your profile and apply."
    else:
        link = "/student/readiness"
        default = "Your readiness evidence is thin. See the suggested next steps and add your projects and skills."
    if no_applications and low_readiness:
        default += " Your readiness page also lists the next steps for your best-fit domain."
    return _add(
        db,
        student.user_id,
        NotificationType.PLACEMENT_NUDGE,
        "A reminder from the placement cell",
        (message or "").strip() or default,
        link,
    )
