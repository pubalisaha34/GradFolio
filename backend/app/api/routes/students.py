"""Student profile (module 2) and the student dashboard.

All `/students/me...` routes act on the logged-in student's own data only.
`GET /students` is for the placement cell and administrators.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_student, require_roles
from app.db.session import get_db
from app.models import (
    Application,
    ApplicationStatus,
    Certification,
    Department,
    Experience,
    Job,
    JobStatus,
    Project,
    Role,
    StudentProfile,
)
from app.schemas.student import (
    ApplicationCard,
    CertificationIn,
    CertificationOut,
    ExperienceIn,
    ExperienceOut,
    JobCard,
    ProjectIn,
    ProjectOut,
    StudentDashboard,
    StudentProfileOut,
    StudentProfileUpdate,
    StudentSummary,
)
from app.services.matching import refresh_match
from app.services.profile import profile_completeness
from app.services.resumes import latest_analysis
from app.services.skills import get_or_create_skills

router = APIRouter(prefix="/students", tags=["students"])

# Applications in these states are finished and no longer count as "active".
_CLOSED_STATUSES = {ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN, ApplicationStatus.SELECTED}


# --- Placement cell / admin --------------------------------------------------


@router.get(
    "",
    response_model=list[StudentSummary],
    dependencies=[Depends(require_roles(Role.PLACEMENT_CELL, Role.ADMIN))],
)
def list_students(db: Session = Depends(get_db)) -> list[StudentProfile]:
    """All student profiles, for the placement cell to manage and verify."""
    return list(db.scalars(select(StudentProfile).order_by(StudentProfile.full_name)))


# --- The student's own profile -----------------------------------------------


@router.get("/me", response_model=StudentProfileOut)
def get_my_profile(student: StudentProfile = Depends(get_current_student)) -> StudentProfile:
    return student


@router.put("/me", response_model=StudentProfileOut)
def update_my_profile(
    data: StudentProfileUpdate,
    student: StudentProfile = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> StudentProfile:
    """Update the profile. Only the fields sent in the request are changed."""
    changes = data.model_dump(exclude_unset=True)

    if "department_id" in changes and changes["department_id"] is not None:
        if db.get(Department, changes["department_id"]) is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unknown department")

    skill_names = changes.pop("skills", None)
    if skill_names is not None:
        student.skills = get_or_create_skills(db, skill_names)

    for field, value in changes.items():
        setattr(student, field, value)

    try:
        db.commit()
    except IntegrityError:
        # The only unique field a student can set is the roll number.
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Roll number already in use")
    db.refresh(student)
    return student


# --- Projects, experience and certifications ---------------------------------
# Each has "add" and "delete". The delete looks the item up *within the
# student's own list*, so nobody can delete another student's data.


def _find_owned(items: list, id_attr: str, item_id: int):
    for item in items:
        if getattr(item, id_attr) == item_id:
            return item
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


@router.post("/me/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def add_project(
    data: ProjectIn, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> Project:
    project = Project(**data.model_dump())
    student.projects.append(project)
    db.commit()
    return project


@router.delete("/me/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> Response:
    student.projects.remove(_find_owned(student.projects, "project_id", project_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/experiences", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
def add_experience(
    data: ExperienceIn, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> Experience:
    experience = Experience(**data.model_dump())
    student.experiences.append(experience)
    db.commit()
    return experience


@router.delete("/me/experiences/{experience_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(
    experience_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> Response:
    student.experiences.remove(_find_owned(student.experiences, "experience_id", experience_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/certifications", response_model=CertificationOut, status_code=status.HTTP_201_CREATED)
def add_certification(
    data: CertificationIn, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> Certification:
    certification = Certification(**data.model_dump())
    student.certifications.append(certification)
    db.commit()
    return certification


@router.delete("/me/certifications/{certification_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certification(
    certification_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> Response:
    student.certifications.remove(_find_owned(student.certifications, "certification_id", certification_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Dashboard ---------------------------------------------------------------


@router.get("/me/dashboard", response_model=StudentDashboard)
def get_my_dashboard(
    student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> StudentDashboard:
    """Everything the student dashboard page shows, in one request."""
    applications = sorted(student.applications, key=lambda a: a.applied_at, reverse=True)

    open_jobs = db.scalars(select(Job).where(Job.status == JobStatus.OPEN).order_by(Job.created_at.desc()))
    job_cards = []
    for job in open_jobs:
        # Eligibility gate first; the match score only exists for eligible jobs (app/services/matching.py).
        result = refresh_match(db, student, job)
        job_cards.append(
            JobCard(
                job_id=job.job_id,
                title=job.title,
                company_name=job.company.name,
                is_eligible=result.is_eligible,
                ineligibility_reasons=result.ineligibility_reasons or [],
                match_score=result.overall_score,
            )
        )
    db.commit()
    # Eligible jobs first, best match first (the eligibility gate comes before any ranking).
    job_cards.sort(key=lambda card: (not card.is_eligible, -(card.match_score or 0)))

    # The newest resume analysis gives the two indicative resume scores.
    analysis = latest_analysis(student)

    return StudentDashboard(
        full_name=student.full_name,
        department_name=student.department.name if student.department else None,
        graduation_year=student.graduation_year,
        cgpa=student.cgpa,
        profile_completeness=profile_completeness(student),
        resume_quality_score=analysis.quality_score if analysis else None,
        ats_score=analysis.ats_score if analysis else None,
        active_applications=sum(1 for a in applications if a.status not in _CLOSED_STATUSES),
        applications=[
            ApplicationCard(
                application_id=a.application_id,
                job_title=a.job.title,
                company_name=a.job.company.name,
                status=a.status,
                applied_at=a.applied_at,
            )
            for a in applications
        ],
        open_jobs=job_cards,
    )
