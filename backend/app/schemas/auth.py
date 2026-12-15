"""Request and response shapes for login, registration and user accounts."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import Role


class Token(BaseModel):
    """Returned by the login endpoint."""

    access_token: str
    token_type: str = "bearer"
    role: Role


class StudentRegister(BaseModel):
    """Students sign themselves up. Other roles are created by an administrator."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)


class UserCreate(BaseModel):
    """Used by an administrator to create any kind of account."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role
    full_name: str = Field(min_length=1, max_length=120)
    # Only for recruiters: the company they belong to (created if it does not exist yet).
    company_name: str | None = Field(default=None, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    email: EmailStr
    role: Role
    is_active: bool
    display_name: str
