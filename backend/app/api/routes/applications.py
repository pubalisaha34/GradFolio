"""The student's own applications: list them and withdraw one.

Applying itself is POST /jobs/{job_id}/apply (app/api/routes/jobs.py).
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_student
from app.api.routes.jobs import application_out
from app.db.session import get_db
from app.models import ApplicationStatus, StudentProfile
from app.schemas.job import ApplicationOut
from app.services.notifications import notify_application_withdrawn

router = APIRouter(prefix="/students/me/applications", tags=["applications"])

# A student can withdraw only before the recruiter has moved on to interviews or a decision.
_WITHDRAWABLE = {ApplicationStatus.APPLIED, ApplicationStatus.SHORTLISTED}


@router.get("", response_model=list[ApplicationOut])
def list_my_applications(student: StudentProfile = Depends(get_current_student)) -> list[ApplicationOut]:
    applications = sorted(student.applications, key=lambda a: a.applied_at, reverse=True)
    return [application_out(a) for a in applications]


@router.post("/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw(
    application_id: int, student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> ApplicationOut:
    # Looked up within the student's own applications, so nobody can touch another student's.
    application = next((a for a in student.applications if a.application_id == application_id), None)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    if application.status not in _WITHDRAWABLE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"An application that is {application.status.value} cannot be withdrawn"
        )
    application.status = ApplicationStatus.WITHDRAWN
    notify_application_withdrawn(db, application)
    db.commit()
    return application_out(application)
