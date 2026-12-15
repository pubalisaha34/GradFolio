"""Small public endpoints: health check and reference data."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Department
from app.schemas.student import DepartmentOut

router = APIRouter(tags=["meta"])


@router.get("/health")
def health() -> dict[str, str]:
    """Used by Docker and monitoring to check that the API is up."""
    return {"status": "ok"}


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db)) -> list[Department]:
    """Departments for the profile form's drop-down."""
    return list(db.scalars(select(Department).order_by(Department.name)))
