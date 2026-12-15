"""Demo data for the recruiter, placement cell and admin screens.

Runs as part of `python -m scripts.seed` (after the basic demo accounts), or on its own:

    python -m scripts.seed_placement

It adds: more students across all five departments, two more companies and a second
recruiter, company profiles, required skills for the Acme job, applications with
match scores, interview rounds, offers and three placement drives. It is safe to run
more than once: if the "Bluepeak Systems" company already exists, it does nothing.

About the match scores: they are made-up demo values written straight into
`job_match_results`, so the ranked applicant list has something to show before the
matching engine runs. When the engine computes real results, the newest ones are shown.

All names, companies and numbers are made up.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import insert, select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    Application,
    ApplicationStatus,
    Company,
    Department,
    DriveStatus,
    InterviewRound,
    Job,
    JobMatchResult,
    JobRequirement,
    JobStatus,
    Offer,
    OfferStatus,
    PlacementDrive,
    RecruiterProfile,
    RequirementType,
    Role,
    RoundResult,
    StudentProfile,
    User,
    application_round,
)
from app.services.skills import get_or_create_skills

DEMO_PASSWORD = "Password123"
MARKER_COMPANY = "Bluepeak Systems"

ACME_REQUIRED = ["Python", "React", "SQL", "REST APIs", "Git", "HTML/CSS", "Docker", "Problem solving"]

# (email name, full name, department, roll, cgpa, backlogs, skills, verified)
STUDENTS = [
    ("kabir", "Kabir Das", "CSE", "CSE2022014", "8.90", 0,
     ["Python", "React", "SQL", "REST APIs", "Git", "Docker", "Problem solving"], True),
    ("ananya", "Ananya Roy", "CSE", "CSE2022021", "8.10", 0,
     ["Python", "Django", "SQL", "Git", "HTML/CSS", "Problem solving"], True),
    ("ishaan", "Ishaan Ghosh", "ECE", "ECE2022007", "7.60", 0,
     ["Python", "React", "SQL", "Git", "HTML/CSS", "Embedded C"], True),
    ("meera", "Meera Pal", "IT", "IT2022018", "7.30", 0,
     ["Python", "SQL", "Git", "HTML/CSS", "JavaScript"], False),
    ("rohan", "Rohan Basu", "CSE", "CSE2022033", "7.10", 0,
     ["Java", "SQL", "Git", "HTML/CSS", "Problem solving"], False),
    ("arjun", "Arjun Dey", "IT", "IT2022005", "6.40", 0, ["Python", "SQL", "Excel"], True),
    ("sneha", "Sneha Mitra", "ECE", "ECE2022019", "8.20", 2, ["Python", "MATLAB", "Embedded C"], True),
    ("priya", "Priya Nandi", "IT", "IT2022026", "8.70", 0,
     ["Python", "Pandas", "SQL", "Power BI", "Statistics"], True),
    ("aditya", "Aditya Bose", "CSE", "CSE2022040", "9.10", 0,
     ["Python", "Machine Learning", "TensorFlow", "Pandas", "SQL"], True),
    ("tanya", "Tanya Kar", "EE", "EE2022011", "7.80", 0, ["Python", "MATLAB", "Excel", "SQL"], True),
    ("rahul", "Rahul Saha", "EE", "EE2022004", "6.90", 1, ["MATLAB", "AutoCAD"], False),
    ("nisha", "Nisha Paul", "ME", "ME2022008", "7.40", 0, ["AutoCAD", "SolidWorks", "Excel"], True),
    ("vikram", "Vikram Sil", "ME", "ME2022015", "6.80", 0, ["AutoCAD", "SolidWorks", "Python"], False),
    ("diya", "Diya Chatterjee", "IT", "IT2022031", "8.00", 0,
     ["Python", "SQL", "Tableau", "Excel", "Statistics"], True),
]

# Applications to the Acme "Software Engineer, Graduate" job: (student, status, demo match score)
ACME_APPLICANTS = [
    ("Riya Sen", ApplicationStatus.SHORTLISTED, "86"),
    ("Kabir Das", ApplicationStatus.SHORTLISTED, "83"),
    ("Ananya Roy", ApplicationStatus.APPLIED, "79"),
    ("Ishaan Ghosh", ApplicationStatus.APPLIED, "74"),
    ("Meera Pal", ApplicationStatus.APPLIED, "71"),
    ("Rohan Basu", ApplicationStatus.APPLIED, "68"),
    ("Arjun Dey", ApplicationStatus.APPLIED, None),  # CGPA 6.4: not eligible, never ranked
    ("Sneha Mitra", ApplicationStatus.APPLIED, None),  # 2 active backlogs: not eligible
]

# Northwind "Data Analyst": (student, status, offer CTC in LPA or None, offer status)
NORTHWIND_APPLICANTS = [
    ("Priya Nandi", ApplicationStatus.SELECTED, "9.50", OfferStatus.ACCEPTED),
    ("Diya Chatterjee", ApplicationStatus.SELECTED, "9.50", OfferStatus.ACCEPTED),
    ("Tanya Kar", ApplicationStatus.SELECTED, "8.00", OfferStatus.EXTENDED),
    ("Nisha Paul", ApplicationStatus.SELECTED, "7.20", OfferStatus.ACCEPTED),
    ("Arjun Dey", ApplicationStatus.REJECTED, None, None),
    ("Vikram Sil", ApplicationStatus.INTERVIEWING, None, None),
]


def seed_placement_demo() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(Company).where(Company.name == MARKER_COMPANY)):
            print("Placement demo data already present, nothing to do.")
            return
        acme = db.scalar(select(Company).where(Company.name == "Acme Technologies"))
        if acme is None:
            print("Run `python -m scripts.seed` first: it creates the basic demo accounts.")
            return

        departments = {d.code: d for d in db.scalars(select(Department))}
        northwind = db.scalar(select(Company).where(Company.name == "Northwind Analytics"))
        zenith = db.scalar(select(Company).where(Company.name == "Zenith Labs"))
        now = datetime.now(UTC)

        # --- Company profiles and new companies ---------------------------------
        acme.location = "Kolkata, Bengaluru"
        acme.description = "Product engineering company building web platforms for logistics and retail."
        northwind.location, northwind.website = "Kolkata", "https://example.org"
        northwind.description = "Data analytics and BI consulting for mid-size businesses."
        zenith.location = "Bengaluru"
        bluepeak = Company(name=MARKER_COMPANY, industry="Cloud services", location="Hyderabad")
        orbit = Company(name="Orbit Motors", industry="Automotive", location="Pune")
        db.add_all([bluepeak, orbit])

        hr = User(
            email="recruiter2@gradfolio.dev",
            password_hash=hash_password(DEMO_PASSWORD),
            role=Role.RECRUITER,
            is_active=True,
        )
        hr.recruiter_profile = RecruiterProfile(full_name="Neha Kapoor", designation="HR Manager", company=northwind)
        db.add(hr)

        # --- Students -------------------------------------------------------------
        students: dict[str, StudentProfile] = {}
        riya = db.scalar(select(StudentProfile).where(StudentProfile.full_name == "Riya Sen"))
        if riya is not None:
            riya.records_verified = True
            students["Riya Sen"] = riya
        for handle, name, dept, roll, cgpa, backlogs, skills, verified in STUDENTS:
            user = User(
                email=f"{handle}@gradfolio.dev",
                password_hash=hash_password(DEMO_PASSWORD),
                role=Role.STUDENT,
                is_active=True,
            )
            user.student_profile = StudentProfile(
                full_name=name,
                department=departments[dept],
                roll_number=roll,
                cgpa=Decimal(cgpa),
                graduation_year=2026,
                active_backlogs=backlogs,
                records_verified=verified,
            )
            db.add(user)
            students[name] = user.student_profile
        db.flush()
        for _handle, name, _dept, _roll, _cgpa, _backlogs, skills, _verified in STUDENTS:
            students[name].skills = get_or_create_skills(db, skills)
            db.flush()  # so the next student's lookup finds skills created here
        if riya is not None:  # give Riya the skills from the mockup
            names = [s.canonical_name for s in riya.skills] + ["REST APIs", "Git", "HTML/CSS", "Problem solving"]
            riya.skills = get_or_create_skills(db, names)
            db.flush()

        # --- Jobs -----------------------------------------------------------------
        acme_job = db.scalar(select(Job).where(Job.company_id == acme.company_id, Job.title.like("Software Engineer%")))
        northwind_job = db.scalar(select(Job).where(Job.company_id == northwind.company_id))
        zenith_job = db.scalar(select(Job).where(Job.company_id == zenith.company_id))

        required = get_or_create_skills(db, ACME_REQUIRED)
        db.flush()
        if not acme_job.requirements:
            acme_job.requirements = [
                JobRequirement(skill=s, requirement_type=RequirementType.REQUIRED, is_mandatory=False)
                for s in required
            ]
        db.add_all(
            [
                Job(
                    company=bluepeak,
                    title="Cloud Support Associate",
                    description="Help customers run workloads on the cloud.",
                    min_cgpa=Decimal("6.5"),
                    status=JobStatus.PENDING_APPROVAL,
                    created_at=now - timedelta(days=2),
                ),
                Job(
                    company=orbit,
                    title="Graduate Engineer Trainee",
                    min_cgpa=Decimal("7.0"),
                    eligible_grad_year=2026,
                    status=JobStatus.PENDING_APPROVAL,
                    created_at=now - timedelta(days=1),
                ),
            ]
        )

        # --- Placement drives -----------------------------------------------------
        tpo = db.scalar(select(User).where(User.email == "tpo@gradfolio.dev"))
        acme_drive = PlacementDrive(
            company=acme,
            created_by=tpo.user_id if tpo else None,
            title="Acme Technologies campus drive",
            academic_year="2026-2027",
            status=DriveStatus.ACTIVE,
            drive_date=date(2026, 12, 18),
            venue="Seminar Hall 2",
            min_cgpa=Decimal("7.0"),
            max_active_backlogs=0,
            eligible_grad_year=2026,
            eligible_departments=[departments["IT"], departments["CSE"], departments["ECE"]],
        )
        northwind_drive = PlacementDrive(
            company=northwind,
            created_by=tpo.user_id if tpo else None,
            title="Northwind Analytics hiring day",
            academic_year="2026-2027",
            status=DriveStatus.ACTIVE,
            drive_date=date(2026, 12, 20),
            venue="Online",
            min_cgpa=Decimal("6.5"),
            eligible_grad_year=2026,
        )
        bluepeak_drive = PlacementDrive(
            company=bluepeak,
            created_by=tpo.user_id if tpo else None,
            title="Bluepeak Systems drive",
            academic_year="2026-2027",
            status=DriveStatus.DRAFT,
            notes="Waiting for the job to be approved.",
        )
        db.add_all([acme_drive, northwind_drive, bluepeak_drive])
        acme_job.drive = acme_drive
        northwind_job.drive = northwind_drive

        # --- Applications, demo match scores and rounds for Acme ------------------
        required_names = [s.canonical_name for s in required]
        acme_apps: dict[str, Application] = {}
        for i, (name, app_status, score) in enumerate(ACME_APPLICANTS):
            student = students[name]
            application = Application(
                job=acme_job, student=student, status=app_status, applied_at=now - timedelta(days=6, hours=i)
            )
            if score is not None:
                have = {s.canonical_name for s in student.skills}
                application.match = JobMatchResult(
                    student_id=student.student_id,
                    job_id=acme_job.job_id,
                    is_eligible=True,
                    overall_score=Decimal(score),
                    matched_skills=[s for s in required_names if s in have],
                    missing_skills=[s for s in required_names if s not in have],
                )
            db.add(application)
            acme_apps[name] = application
        db.flush()

        aptitude = InterviewRound(
            job_id=acme_job.job_id, round_no=1, name="Aptitude test", scheduled_at=now - timedelta(days=2)
        )
        technical = InterviewRound(
            job_id=acme_job.job_id,
            round_no=2,
            name="Technical interview",
            scheduled_at=datetime(2026, 12, 18, 4, 30, tzinfo=UTC),  # 10:00 IST on the drive day
        )
        db.add_all([aptitude, technical])
        db.flush()
        for name in ("Riya Sen", "Kabir Das"):
            db.execute(
                insert(application_round).values(
                    application_id=acme_apps[name].application_id, round_id=aptitude.round_id, result=RoundResult.PASSED
                )
            )
            db.execute(
                insert(application_round).values(
                    application_id=acme_apps[name].application_id,
                    round_id=technical.round_id,
                    result=RoundResult.SCHEDULED,
                )
            )
            acme_apps[name].status = ApplicationStatus.INTERVIEWING

        # --- Northwind: a finished hiring with offers -----------------------------
        for i, (name, app_status, ctc, offer_status) in enumerate(NORTHWIND_APPLICANTS):
            application = Application(
                job=northwind_job,
                student=students[name],
                status=app_status,
                applied_at=now - timedelta(days=12, hours=i),
            )
            if ctc is not None:
                application.offer = Offer(ctc_lpa=Decimal(ctc), joining_date=date(2027, 7, 1), status=offer_status)
            db.add(application)

        # --- Zenith: one application, plus an offer from Zenith for Aditya ---------
        db.add(
            Application(
                job=zenith_job,
                student=students["Aditya Bose"],
                status=ApplicationStatus.SELECTED,
                applied_at=now - timedelta(days=9),
                offer=Offer(ctc_lpa=Decimal("24.00"), joining_date=date(2027, 7, 15), status=OfferStatus.ACCEPTED),
            )
        )

        db.commit()
        print("Placement demo data created (students, applications, drives, rounds and offers).")
        print("Extra logins: recruiter2@gradfolio.dev (Northwind), and students such as kabir@gradfolio.dev.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_placement_demo()
