"""Fill an empty database with demo data so the app can be tried straight away.

Run from the backend folder (after `alembic upgrade head`):

    python -m scripts.seed

It is safe to run more than once: if the demo admin already exists, it does nothing.

Demo accounts (password for all: Password123):
    admin@gradfolio.dev      administrator
    tpo@gradfolio.dev        placement cell
    recruiter@gradfolio.dev  recruiter (Acme Technologies)
    student@gradfolio.dev    student (sample profile filled in)

All names and companies are made up.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.domains.service import sync_frameworks
from app.models import (
    Certification,
    Company,
    Department,
    Job,
    JobStatus,
    Project,
    RecruiterProfile,
    Role,
    StudentProfile,
    User,
)
from app.services.skills import get_or_create_skills

DEMO_PASSWORD = "Password123"

DEPARTMENTS = [
    ("IT", "Information Technology"),
    ("CSE", "Computer Science and Engineering"),
    ("ECE", "Electronics and Communication Engineering"),
    ("EE", "Electrical Engineering"),
    ("ME", "Mechanical Engineering"),
]


def make_user(email: str, role: Role) -> User:
    return User(email=email, password_hash=hash_password(DEMO_PASSWORD), role=role, is_active=True)


def seed() -> None:
    db = SessionLocal()
    try:
        # The nine domain frameworks (app/domains/frameworks.json) -> domains tables.
        # Runs every time, so editing the config and re-running the seed updates them.
        sync_frameworks(db)
        db.commit()

        if db.scalar(select(User).where(User.email == "admin@gradfolio.dev")):
            print("Demo data already present, nothing to do.")
            return

        departments = {code: Department(code=code, name=name) for code, name in DEPARTMENTS}
        db.add_all(departments.values())

        # --- Staff accounts --------------------------------------------------
        db.add(make_user("admin@gradfolio.dev", Role.ADMIN))
        db.add(make_user("tpo@gradfolio.dev", Role.PLACEMENT_CELL))

        # --- Companies and a recruiter --------------------------------------
        acme = Company(name="Acme Technologies", industry="Software", website="https://example.com")
        northwind = Company(name="Northwind Analytics", industry="Analytics")
        zenith = Company(name="Zenith Labs", industry="AI research")
        recruiter = make_user("recruiter@gradfolio.dev", Role.RECRUITER)
        recruiter.recruiter_profile = RecruiterProfile(
            full_name="Demo Recruiter", designation="Campus Hiring Lead", company=acme
        )
        db.add(recruiter)

        # --- Open jobs (to show eligible / not eligible on the dashboard) ---
        db.add_all(
            [
                Job(
                    company=acme,
                    recruiter=recruiter.recruiter_profile,
                    title="Software Engineer, Graduate",
                    description="Build and maintain web services.",
                    min_cgpa=Decimal("7.0"),
                    max_active_backlogs=0,
                    eligible_grad_year=2026,
                    status=JobStatus.OPEN,
                ),
                Job(
                    company=northwind,
                    title="Data Analyst",
                    min_cgpa=Decimal("6.5"),
                    status=JobStatus.OPEN,
                ),
                Job(
                    company=zenith,
                    title="ML Engineer Trainee",
                    min_cgpa=Decimal("8.5"),
                    status=JobStatus.OPEN,
                ),
            ]
        )

        # --- A student with a partly filled profile -------------------------
        student = make_user("student@gradfolio.dev", Role.STUDENT)
        student.student_profile = StudentProfile(
            full_name="Riya Sen",
            department=departments["IT"],
            roll_number="IT2022001",
            cgpa=Decimal("8.40"),
            graduation_year=2026,
            active_backlogs=0,
            projects=[
                Project(
                    title="Campus events app",
                    description="A web app for listing and registering for college events.",
                    tech_stack="Next.js, FastAPI, PostgreSQL",
                )
            ],
            certifications=[
                Certification(name="Cloud Practitioner", issuer="Example Cloud", issue_date=date(2025, 6, 1))
            ],
        )
        db.add(student)
        db.flush()  # so the skill lookup below sees nothing half-written
        student.student_profile.skills = get_or_create_skills(db, ["Python", "SQL", "React", "FastAPI"])

        db.commit()
        print(f"Demo data created. Log in with any demo account and the password {DEMO_PASSWORD!r}.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
