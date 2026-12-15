"""Shared FastAPI dependencies: the database session, the logged-in user and role checks.

Every protected route declares what it needs, for example:

    @router.get("/students")
    def list_students(user: User = Depends(require_roles(Role.PLACEMENT_CELL, Role.ADMIN))): ...

FastAPI then runs these checks before the route body, so the rules live in one place.
"""

from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Role, StudentProfile, User

# Reads the "Authorization: Bearer <token>" header. `tokenUrl` also powers the
# "Authorize" button in the interactive docs at /docs.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{get_settings().api_prefix}/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Authentication: who is calling? Returns the user or answers 401."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_roles(*allowed_roles: Role) -> Callable[..., User]:
    """Authorisation: build a dependency that only lets the given roles through (else 403)."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed for your role")
        return user

    return checker


def get_current_student(user: User = Depends(require_roles(Role.STUDENT))) -> StudentProfile:
    """The logged-in student's own profile. Ownership is guaranteed: it comes from the token."""
    if user.student_profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")
    return user.student_profile
