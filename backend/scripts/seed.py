"""Fill an empty database with demo data so the app can be tried straight away.

Run from the backend folder (after `alembic upgrade head`):

    python -m scripts.seed

It is safe to run more than once: if the demo admin already exists, it skips the basic
accounts. It then adds the recruiter / placement cell demo data from seed_placement.py
(also only once), so running it again on an older database fills the new screens.

Demo accounts (password for all: Password123):
    admin@gradfolio.dev      administrator
    tpo@gradfolio.dev        placement cell
    recruiter@gradfolio.dev  recruiter (Acme Technologies)
    recruiter2@gradfolio.dev recruiter (Northwind Analytics)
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
    Project,
    RecruiterProfile,
    Role,
    StudentProfile,
    User,
)
from app.schemas.job import JobIn
from app.services.jobs import apply_job_form
from app.services.skills import get_or_create_skills
from scripts.seed_notifications import seed_notifications_demo
from scripts.seed_placement import seed_placement_demo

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

        # --- Open jobs, with skills (to show eligible / not eligible and match scores) ---
        db.flush()  # the companies and departments need ids before the jobs refer to them
        demo_jobs = [
            (acme, recruiter.recruiter_profile, JobIn(
                title="Software Engineer, Graduate",
                description="Build and maintain web services and REST APIs in Python (FastAPI or Django) "
                "with a React front end and PostgreSQL. You will write tests and deploy with Docker.",
                location="Kolkata", ctc_lpa=Decimal("7.5"), status="open",
                required_skills=["Python", "Django", "React", "SQL"], preferred_skills=["Docker", "Git"],
                min_cgpa=Decimal("7.0"), max_active_backlogs=0, eligible_grad_year=2026,
                eligible_department_ids=[departments[c].department_id for c in ("IT", "CSE")],
                min_experience_months=2, preferred_certifications=["Cloud Practitioner"],
            )),
            (northwind, None, JobIn(
                title="Data Analyst",
                description="Clean and analyse business data, build dashboards in Power BI and present findings.",
                location="Bengaluru", ctc_lpa=Decimal("6"), status="open",
                required_skills=["SQL", "Excel", "Power BI"], preferred_skills=["Python", "Pandas"],
                min_cgpa=Decimal("6.5"),
            )),
            (zenith, None, JobIn(
                title="ML Engineer Trainee",
                description="Train and evaluate deep learning models for computer vision with PyTorch.",
                location="Remote", ctc_lpa=Decimal("9"), status="open",
                required_skills=["Python", "PyTorch", "Machine Learning"], preferred_skills=["OpenCV"],
                min_cgpa=Decimal("8.5"),
            )),
        ]
        for company, owner, form in demo_jobs:
            job = Job(company=company, recruiter=owner)
            db.add(job)
            apply_job_form(db, job, form)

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
    seed_placement_demo()
    seed_notifications_demo()
