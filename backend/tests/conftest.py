"""Shared test setup.

Tests run against a fresh in-memory SQLite database by default, so they need no
running PostgreSQL. Set TEST_DATABASE_URL to run them against PostgreSQL instead.
Every test gets empty tables.
"""

import os
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Company, Department, Job, JobStatus, Role, StudentProfile, User
from app.services.storage import LocalStorage, get_storage

PASSWORD = "Password123"

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite://")
if TEST_DATABASE_URL.startswith("sqlite"):
    # StaticPool keeps one shared connection, so the in-memory database survives between sessions.
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
else:
    engine = create_engine(TEST_DATABASE_URL)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db() -> Generator[Session, None, None]:
    Base.metadata.create_all(engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture
def client(db: Session, tmp_path) -> Generator[TestClient, None, None]:
    """An HTTP client for the app, wired to the test database and a temporary file store."""

    def override_get_db() -> Generator[Session, None, None]:
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    # Uploaded files go to a temporary folder that pytest deletes afterwards.
    app.dependency_overrides[get_storage] = lambda: LocalStorage(tmp_path / "storage")
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# --- Helpers -----------------------------------------------------------------

SAMPLES = Path(__file__).parent / "samples"


def sample_pdf(name: str) -> bytes:
    """The bytes of one of the sample resumes in tests/samples (see scripts/make_sample_resumes.py)."""
    return (SAMPLES / name).read_bytes()


def create_user(db: Session, email: str, role: Role, full_name: str = "Test User") -> User:
    user = User(email=email, password_hash=hash_password(PASSWORD), role=role, is_active=True)
    if role == Role.STUDENT:
        user.student_profile = StudentProfile(full_name=full_name, active_backlogs=0)
    db.add(user)
    db.commit()
    return user


def login(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    """Log in and return the Authorization header to send with later requests."""
    response = client.post("/api/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def users(db: Session) -> dict[Role, User]:
    """One user for each of the four roles."""
    return {
        Role.STUDENT: create_user(db, "student@test.dev", Role.STUDENT, "Riya Sen"),
        Role.RECRUITER: create_user(db, "recruiter@test.dev", Role.RECRUITER),
        Role.PLACEMENT_CELL: create_user(db, "tpo@test.dev", Role.PLACEMENT_CELL),
        Role.ADMIN: create_user(db, "admin@test.dev", Role.ADMIN),
    }


@pytest.fixture
def department(db: Session) -> Department:
    dept = Department(code="IT", name="Information Technology")
    db.add(dept)
    db.commit()
    return dept


@pytest.fixture
def open_jobs(db: Session) -> list[Job]:
    company = Company(name="Acme Technologies")
    jobs = [
        Job(company=company, title="Software Engineer", min_cgpa=Decimal("7.0"), status=JobStatus.OPEN),
        Job(company=company, title="ML Engineer", min_cgpa=Decimal("9.0"), status=JobStatus.OPEN),
        Job(company=company, title="Hidden draft", status=JobStatus.DRAFT),
    ]
    db.add_all(jobs)
    db.commit()
    return jobs
