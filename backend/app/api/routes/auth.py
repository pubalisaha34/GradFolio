"""Registration, login and "who am I"."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import Role, StudentProfile, User
from app.schemas.auth import StudentRegister, Token, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_student(data: StudentRegister, db: Session = Depends(get_db)) -> User:
    """Create a student account together with an empty student profile."""
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(email=email, password_hash=hash_password(data.password), role=Role.STUDENT, is_active=True)
    user.student_profile = StudentProfile(full_name=data.full_name, active_backlogs=0)
    db.add(user)
    db.commit()
    return user


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    """Log in with email and password (sent as form fields `username` and `password`).

    Using the standard OAuth2 form means the "Authorize" button in /docs works too.
    """
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    # Same message whether the email or the password is wrong, so attackers
    # cannot find out which emails are registered.
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    return Token(access_token=create_access_token(user.user_id, user.role.value), role=user.role)


@router.get("/me", response_model=UserOut)
def read_me(user: User = Depends(get_current_user)) -> User:
    return user
