"""Small public endpoints: health check and reference data."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Department
from app.schemas.student import DepartmentOut

router = APIRouter(tags=["meta"])


@router.get("/health")
def health() -> dict[str, str]:
    """Used by Docker and monitoring to check that the API is up."""
    return {"status": "ok"}


@router.get("/health/db")
def health_db(db: Session = Depends(get_db)) -> dict[str, str]:
    """Also checks that the database answers. Use it by hand after deploying; the hosting
    service's automatic health check uses /health, so a sleeping free database is not woken
    up every few seconds."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="The database cannot be reached")
    return {"status": "ok", "database": "ok"}


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db)) -> list[Department]:
    """Departments for the profile form's drop-down."""
    return list(db.scalars(select(Department).order_by(Department.name)))
