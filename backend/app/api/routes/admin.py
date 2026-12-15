"""User management for administrators (module 10, first part)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models import Company, RecruiterProfile, Role, StudentProfile, User
from app.schemas.auth import UserCreate, UserOut

# Every route in this router is admin-only.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_roles(Role.ADMIN))])


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)) -> list[User]:
    return list(db.scalars(select(User).order_by(User.user_id)))


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: Session = Depends(get_db)) -> User:
    """Create an account of any role, with the matching profile where one exists."""
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(email=email, password_hash=hash_password(data.password), role=data.role, is_active=True)

    if data.role == Role.STUDENT:
        user.student_profile = StudentProfile(full_name=data.full_name, active_backlogs=0)
    elif data.role == Role.RECRUITER:
        if not data.company_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="company_name is required for recruiters"
            )
        company = db.scalar(select(Company).where(Company.name == data.company_name))
        if company is None:
            company = Company(name=data.company_name)
        user.recruiter_profile = RecruiterProfile(full_name=data.full_name, company=company)
    # Placement cell and admin accounts have no separate profile table.

    db.add(user)
    db.commit()
    return user
