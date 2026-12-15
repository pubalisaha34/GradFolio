"""Request and response shapes for the administrator screens (FR-A1, FR-A2)."""

from pydantic import BaseModel, Field


class UserUpdate(BaseModel):
    """Turn an account on or off, or set a new password. Anything left out stays as it is."""

    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class DepartmentIn(BaseModel):
    code: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9&-]+$", examples=["IT"])
    name: str = Field(min_length=1, max_length=120, examples=["Information Technology"])


class DepartmentRow(BaseModel):
    department_id: int
    code: str
    name: str
    students: int
