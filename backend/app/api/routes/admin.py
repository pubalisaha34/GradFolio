"""User and department management for administrators (module 10, FR-A1 and FR-A2)."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models import Company, Department, RecruiterProfile, Role, StudentProfile, User
from app.schemas.admin import DepartmentIn, DepartmentRow, UserUpdate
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


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    data: UserUpdate,
    db: Session = Depends(get_db),
    me: User = Depends(require_roles(Role.ADMIN)),
) -> User:
    """Disable or re-enable an account, or reset its password. A disabled account cannot log in."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if data.is_active is False and user.user_id == me.user_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You cannot disable your own account")
    if data.is_active is not None:
        user.is_active = data.is_active
    if data.password:
        user.password_hash = hash_password(data.password)
    db.commit()
    return user


# --- Departments ---------------------------------------------------------------


def _department_rows(db: Session) -> list[DepartmentRow]:
    counts = dict(
        db.execute(select(StudentProfile.department_id, func.count()).group_by(StudentProfile.department_id)).all()
    )
    return [
        DepartmentRow(department_id=d.department_id, code=d.code, name=d.name, students=counts.get(d.department_id, 0))
        for d in db.scalars(select(Department).order_by(Department.code))
    ]


def _check_unique_code(db: Session, code: str, department_id: int | None = None) -> None:
    existing = db.scalar(select(Department).where(func.upper(Department.code) == code.upper()))
    if existing is not None and existing.department_id != department_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Department code {code.upper()} exists")


@router.get("/departments", response_model=list[DepartmentRow])
def list_departments(db: Session = Depends(get_db)) -> list[DepartmentRow]:
    return _department_rows(db)


@router.post("/departments", response_model=DepartmentRow, status_code=status.HTTP_201_CREATED)
def create_department(data: DepartmentIn, db: Session = Depends(get_db)) -> DepartmentRow:
    _check_unique_code(db, data.code)
    department = Department(code=data.code.upper(), name=data.name.strip())
    db.add(department)
    db.commit()
    return DepartmentRow(department_id=department.department_id, code=department.code, name=department.name, students=0)


@router.put("/departments/{department_id}", response_model=DepartmentRow)
def update_department(department_id: int, data: DepartmentIn, db: Session = Depends(get_db)) -> DepartmentRow:
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _check_unique_code(db, data.code, department_id)
    department.code, department.name = data.code.upper(), data.name.strip()
    db.commit()
    return next(r for r in _department_rows(db) if r.department_id == department_id)


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete a department that no student belongs to."""
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    in_use = db.scalar(select(func.count()).select_from(StudentProfile).where(StudentProfile.department_id == department_id))
    if in_use:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"{in_use} student(s) belong to this department; move them first"
        )
    db.delete(department)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
