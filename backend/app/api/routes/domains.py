"""Domain Readiness (module 5): readiness per career domain from documented evidence.

GET  /domains                                 the nine frameworks (any logged-in user)
GET  /students/me/domain-readiness            readiness right now, from the current profile
POST /students/me/domain-readiness            the same, and save it as a snapshot
GET  /students/me/domain-readiness/history    saved snapshots, newest first

Scores are indicative platform indicators of documented evidence, not a measure of
competence; every response carries that disclaimer.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_student, get_current_user
from app.db.session import get_db
from app.domains.engine import load_frameworks
from app.domains.service import assessment_history, current_readiness, save_assessment
from app.models import StudentProfile
from app.schemas.domain import AssessmentHistoryItem, DomainFrameworks, DomainReadiness

router = APIRouter(tags=["domain readiness"])


def _last_saved(db: Session, student: StudentProfile):
    newest = assessment_history(db, student, limit=1)
    return newest[0].created_at if newest else None


@router.get("/domains", response_model=DomainFrameworks, dependencies=[Depends(get_current_user)])
def list_domains() -> dict:
    """The competency frameworks, weights and evidence points in use (for transparency)."""
    return load_frameworks()


@router.get("/students/me/domain-readiness", response_model=DomainReadiness)
def get_readiness(
    student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> DomainReadiness:
    result, resume_id = current_readiness(student)
    return DomainReadiness(**result, resume_id=resume_id, last_saved_at=_last_saved(db, student))


@router.post("/students/me/domain-readiness", response_model=DomainReadiness)
def save_readiness(
    student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> DomainReadiness:
    result, resume_id = save_assessment(db, student)
    db.commit()
    return DomainReadiness(**result, resume_id=resume_id, last_saved_at=_last_saved(db, student))


@router.get("/students/me/domain-readiness/history", response_model=list[AssessmentHistoryItem])
def readiness_history(
    student: StudentProfile = Depends(get_current_student), db: Session = Depends(get_db)
) -> list[AssessmentHistoryItem]:
    return [
        AssessmentHistoryItem(
            assessment_id=a.assessment_id,
            domain_slug=a.domain.slug,
            domain_name=a.domain.name,
            readiness_score=float(a.readiness_score),
            config_version=a.config_version,
            created_at=a.created_at,
        )
        for a in assessment_history(db, student)
    ]
