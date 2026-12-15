"""Placement cell (TPO) screens (module 9): the season dashboard, student records,
companies and recruiters, placement drives with their eligibility rules, application
and offer monitoring, and department-wise reports (FR-P1 to FR-P6).

Job approval (FR-P4, second half) belongs to the job-posting module; the dashboard
here only counts the jobs waiting for it.
"""

import csv
import io
from collections import Counter
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models import (
    Application,
    ApplicationStatus,
    Company,
    Department,
    DriveStatus,
    Job,
    JobStatus,
    Offer,
    OfferStatus,
    PlacementDrive,
    RecruiterProfile,
    Role,
    RoundResult,
    StudentProfile,
    User,
    application_round,
)
from app.schemas.placement import (
    ApplicationMonitorRow,
    AttachableJob,
    CompanyIn,
    CompanyRow,
    DepartmentReportRow,
    DriveIn,
    DriveJob,
    DriveJobsIn,
    DriveOut,
    PlacementOfferRow,
    PlacementOverview,
    RecruiterIn,
    RecruiterOut,
    StudentApplicationRow,
    StudentRecord,
    StudentRecordDetail,
    StudentRecordUpdate,
)
from app.schemas.student import DepartmentOut
from app.services.placement import (
    best_ctc,
    check_drive_eligibility,
    department_stats,
    eligibility_summary,
    placed_offers,
)
from app.services.notifications import notify_drive_opened
from app.services.ranking import match_for
from app.services.resumes import latest_analysis

# Placement cell only. Administrators manage accounts on their own screens.
router = APIRouter(
    prefix="/placement", tags=["placement cell"], dependencies=[Depends(require_roles(Role.PLACEMENT_CELL))]
)

_PAST_SHORTLIST = {ApplicationStatus.SHORTLISTED, ApplicationStatus.INTERVIEWING, ApplicationStatus.SELECTED}


def current_season(today: date | None = None) -> str:
    """The academic year a placement season belongs to: July to June, e.g. "2026-2027"."""
    today = today or date.today()
    start = today.year if today.month >= 7 else today.year - 1
    return f"{start}-{start + 1}"


def _not_found(what: str = "Not found") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=what)


# --- Students (FR-P1) -------------------------------------------------------


def _student_record(student: StudentProfile) -> StudentRecord:
    offers = placed_offers(student)
    return StudentRecord(
        student_id=student.student_id,
        full_name=student.full_name,
        email=student.email,
        department_code=student.department_code,
        roll_number=student.roll_number,
        cgpa=student.cgpa,
        graduation_year=student.graduation_year,
        active_backlogs=student.active_backlogs,
        records_verified=student.records_verified,
        applications=sum(1 for a in student.applications if a.status != ApplicationStatus.WITHDRAWN),
        offers=len(offers),
        placed=bool(offers),
        best_ctc_lpa=best_ctc(offers),
    )


def _student_detail(student: StudentProfile) -> StudentRecordDetail:
    analysis = latest_analysis(student)
    applications = sorted(student.applications, key=lambda a: a.applied_at, reverse=True)
    return StudentRecordDetail(
        **_student_record(student).model_dump(),
        department=DepartmentOut.model_validate(student.department) if student.department else None,
        skills=[s.canonical_name for s in student.skills],
        resume_quality_score=analysis.quality_score if analysis else None,
        ats_score=analysis.ats_score if analysis else None,
        application_list=[
            StudentApplicationRow(
                application_id=a.application_id,
                job_title=a.job.title,
                company_name=a.job.company.name,
                status=a.status,
                applied_at=a.applied_at,
                offer_status=a.offer.status if a.offer else None,
                ctc_lpa=a.offer.ctc_lpa if a.offer else None,
            )
            for a in applications
        ],
    )


@router.get("/students", response_model=list[StudentRecord])
def list_students(
    q: str | None = None,
    department_id: int | None = None,
    graduation_year: int | None = None,
    placed: bool | None = None,
    verified: bool | None = None,
    db: Session = Depends(get_db),
):
    """Student records with placement status. Filter by name/roll/email (`q`), department,
    batch, placed or not, and verified or not."""
    query = select(StudentProfile).join(User).order_by(StudentProfile.full_name)
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(
            func.lower(StudentProfile.full_name).like(like)
            | func.lower(func.coalesce(StudentProfile.roll_number, "")).like(like)
            | func.lower(User.email).like(like)
        )
    if department_id is not None:
        query = query.where(StudentProfile.department_id == department_id)
    if graduation_year is not None:
        query = query.where(StudentProfile.graduation_year == graduation_year)
    if verified is not None:
        query = query.where(StudentProfile.records_verified == verified)
    rows = [_student_record(s) for s in db.scalars(query)]
    if placed is not None:
        rows = [r for r in rows if r.placed == placed]
    return rows


@router.get("/students/{student_id}", response_model=StudentRecordDetail)
def get_student(student_id: int, db: Session = Depends(get_db)):
    student = db.get(StudentProfile, student_id)
    if student is None:
        raise _not_found()
    return _student_detail(student)


@router.put("/students/{student_id}", response_model=StudentRecordDetail)
def update_student(student_id: int, data: StudentRecordUpdate, db: Session = Depends(get_db)):
    """Correct academic details against college records, and mark the record verified."""
    student = db.get(StudentProfile, student_id)
    if student is None:
        raise _not_found()
    changes = data.model_dump(exclude_unset=True)
    if changes.get("department_id") is not None and db.get(Department, changes["department_id"]) is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unknown department")
    for field, value in changes.items():
        setattr(student, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Roll number already in use")
    db.refresh(student)
    return _student_detail(student)


# --- Companies and recruiters (FR-P2) -------------------------------------


def _company_row(db: Session, company: Company) -> CompanyRow:
    job_ids = select(Job.job_id).where(Job.company_id == company.company_id)
    return CompanyRow(
        company_id=company.company_id,
        name=company.name,
        industry=company.industry,
        website=company.website,
        location=company.location,
        description=company.description,
        recruiters=[
            RecruiterOut(
                user_id=r.user_id,
                full_name=r.full_name,
                email=r.user.email,
                designation=r.designation,
                is_active=r.user.is_active,
            )
            for r in sorted(company.recruiters, key=lambda r: r.full_name)
        ],
        jobs=db.scalar(select(func.count()).select_from(Job).where(Job.company_id == company.company_id)) or 0,
        drives=db.scalar(
            select(func.count()).select_from(PlacementDrive).where(PlacementDrive.company_id == company.company_id)
        )
        or 0,
        offers=db.scalar(
            select(func.count()).select_from(Offer).join(Application).where(Application.job_id.in_(job_ids))
        )
        or 0,
    )


@router.get("/companies", response_model=list[CompanyRow])
def list_companies(db: Session = Depends(get_db)):
    return [_company_row(db, c) for c in db.scalars(select(Company).order_by(Company.name))]


@router.post("/companies", response_model=CompanyRow, status_code=status.HTTP_201_CREATED)
def create_company(data: CompanyIn, db: Session = Depends(get_db)):
    if db.scalar(select(Company).where(func.lower(Company.name) == data.name.strip().lower())):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A company with this name exists")
    company = Company(**{**data.model_dump(), "name": data.name.strip()})
    db.add(company)
    db.commit()
    return _company_row(db, company)


@router.put("/companies/{company_id}", response_model=CompanyRow)
def update_company(company_id: int, data: CompanyIn, db: Session = Depends(get_db)):
    company = db.get(Company, company_id)
    if company is None:
        raise _not_found()
    for field, value in data.model_dump().items():
        setattr(company, field, value.strip() if field == "name" else value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A company with this name exists")
    return _company_row(db, company)


@router.post("/companies/{company_id}/recruiters", response_model=CompanyRow, status_code=status.HTTP_201_CREATED)
def add_recruiter(company_id: int, data: RecruiterIn, db: Session = Depends(get_db)):
    """Create a recruiter login for the company. Give the password to the recruiter securely."""
    company = db.get(Company, company_id)
    if company is None:
        raise _not_found()
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(email=email, password_hash=hash_password(data.password), role=Role.RECRUITER, is_active=True)
    user.recruiter_profile = RecruiterProfile(full_name=data.full_name, designation=data.designation, company=company)
    db.add(user)
    db.commit()
    db.refresh(company)
    return _company_row(db, company)


# --- Placement drives (FR-P3, FR-P4) --------------------------------------


def _drive_out(db: Session, drive: PlacementDrive, students: list[StudentProfile]) -> DriveOut:
    jobs = list(db.scalars(select(Job).where(Job.drive_id == drive.drive_id).order_by(Job.title)))
    applications = [
        a for job in jobs for a in db.scalars(select(Application).where(Application.job_id == job.job_id))
        if a.status != ApplicationStatus.WITHDRAWN
    ]
    shortlisted = sum(1 for a in applications if a.status in _PAST_SHORTLIST)
    offers = sum(1 for a in applications if a.offer is not None)
    in_interviews = any(a.status == ApplicationStatus.INTERVIEWING for a in applications)

    if drive.status == DriveStatus.DRAFT:
        stage = "Draft"
    elif drive.status == DriveStatus.CLOSED:
        stage = "Closed"
    elif offers:
        stage = "Offers made"
    elif in_interviews:
        stage = "Interviews"
    elif shortlisted:
        stage = "Shortlisting"
    else:
        stage = "Applications open"

    return DriveOut(
        drive_id=drive.drive_id,
        company_id=drive.company_id,
        company_name=drive.company.name,
        title=drive.title,
        academic_year=drive.academic_year,
        status=drive.status,
        drive_date=drive.drive_date,
        venue=drive.venue,
        notes=drive.notes,
        min_cgpa=drive.min_cgpa,
        max_active_backlogs=drive.max_active_backlogs,
        eligible_grad_year=drive.eligible_grad_year,
        departments=[DepartmentOut.model_validate(d) for d in drive.eligible_departments],
        eligibility=eligibility_summary(
            drive.min_cgpa,
            drive.max_active_backlogs,
            drive.eligible_grad_year,
            [d.code for d in drive.eligible_departments],
        ),
        eligible_students=sum(1 for s in students if not check_drive_eligibility(s, drive)),
        applied=len(applications),
        shortlisted=shortlisted,
        offers=offers,
        stage=stage,
        jobs=[
            DriveJob(
                job_id=j.job_id,
                title=j.title,
                status=j.status,
                applicants=sum(1 for a in applications if a.job_id == j.job_id),
            )
            for j in jobs
        ],
    )


def _drive_rows(db: Session, academic_year: str | None = None) -> list[DriveOut]:
    query = select(PlacementDrive).order_by(
        PlacementDrive.drive_date.is_(None), PlacementDrive.drive_date, PlacementDrive.drive_id
    )
    if academic_year:
        query = query.where(PlacementDrive.academic_year == academic_year)
    students = list(db.scalars(select(StudentProfile)))
    return [_drive_out(db, d, students) for d in db.scalars(query)]


def _apply_drive(db: Session, drive: PlacementDrive, data: DriveIn) -> None:
    if db.get(Company, data.company_id) is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unknown company")
    departments = list(db.scalars(select(Department).where(Department.department_id.in_(data.department_ids))))
    if len(departments) != len(set(data.department_ids)):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unknown department")
    for field, value in data.model_dump(exclude={"department_ids"}).items():
        setattr(drive, field, value)
    drive.eligible_departments = departments


@router.get("/drives", response_model=list[DriveOut])
def list_drives(academic_year: str | None = None, db: Session = Depends(get_db)):
    return _drive_rows(db, academic_year)


@router.post("/drives", response_model=DriveOut, status_code=status.HTTP_201_CREATED)
def create_drive(data: DriveIn, db: Session = Depends(get_db), user: User = Depends(require_roles(Role.PLACEMENT_CELL))):
    drive = PlacementDrive(created_by=user.user_id)
    _apply_drive(db, drive, data)
    db.add(drive)
    db.flush()
    notify_drive_opened(db, drive)  # only if it was created as active
    db.commit()
    return _drive_out(db, drive, list(db.scalars(select(StudentProfile))))


@router.get("/drives/{drive_id}", response_model=DriveOut)
def get_drive(drive_id: int, db: Session = Depends(get_db)):
    drive = db.get(PlacementDrive, drive_id)
    if drive is None:
        raise _not_found()
    return _drive_out(db, drive, list(db.scalars(select(StudentProfile))))


@router.put("/drives/{drive_id}", response_model=DriveOut)
def update_drive(drive_id: int, data: DriveIn, db: Session = Depends(get_db)):
    """Change the drive, including its eligibility rules and status."""
    drive = db.get(PlacementDrive, drive_id)
    if drive is None:
        raise _not_found()
    was_active = drive.status == DriveStatus.ACTIVE
    _apply_drive(db, drive, data)
    db.flush()
    if not was_active:
        notify_drive_opened(db, drive)  # a draft drive that has just been opened
    db.commit()
    return _drive_out(db, drive, list(db.scalars(select(StudentProfile))))


@router.get("/drives/{drive_id}/attachable-jobs", response_model=list[AttachableJob])
def attachable_jobs(drive_id: int, db: Session = Depends(get_db)):
    """Jobs of the drive's company, for the "attach jobs" picker."""
    drive = db.get(PlacementDrive, drive_id)
    if drive is None:
        raise _not_found()
    jobs = db.scalars(select(Job).where(Job.company_id == drive.company_id).order_by(Job.title))
    return [
        AttachableJob(job_id=j.job_id, title=j.title, company_name=j.company.name, status=j.status, drive_id=j.drive_id)
        for j in jobs
    ]


@router.put("/drives/{drive_id}/jobs", response_model=DriveOut)
def set_drive_jobs(drive_id: int, data: DriveJobsIn, db: Session = Depends(get_db)):
    """Attach exactly these jobs to the drive (jobs left out are detached).

    Only jobs of the drive's company can be attached.
    """
    drive = db.get(PlacementDrive, drive_id)
    if drive is None:
        raise _not_found()
    wanted = set(data.job_ids)
    jobs = list(db.scalars(select(Job).where(Job.job_id.in_(wanted))))
    if len(jobs) != len(wanted) or any(j.company_id != drive.company_id for j in jobs):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only jobs of the drive's company can be attached"
        )
    for job in db.scalars(select(Job).where(Job.drive_id == drive_id)):
        if job.job_id not in wanted:
            job.drive_id = None
    for job in jobs:
        job.drive_id = drive_id
    db.commit()
    return _drive_out(db, drive, list(db.scalars(select(StudentProfile))))


@router.delete("/drives/{drive_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_drive(drive_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete a drive that is still a draft. Its jobs stay, without a drive."""
    drive = db.get(PlacementDrive, drive_id)
    if drive is None:
        raise _not_found()
    if drive.status != DriveStatus.DRAFT:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft drives can be deleted; close it instead")
    for job in db.scalars(select(Job).where(Job.drive_id == drive_id)):
        job.drive_id = None
    db.delete(drive)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Monitoring (FR-P5) -----------------------------------------------------


@router.get("/applications", response_model=list[ApplicationMonitorRow])
def monitor_applications(
    status_filter: ApplicationStatus | None = Query(default=None, alias="status"),
    company_id: int | None = None,
    drive_id: int | None = None,
    department_id: int | None = None,
    db: Session = Depends(get_db),
):
    """Every application across all companies, newest first, with optional filters."""
    query = (
        select(Application)
        .join(Job, Job.job_id == Application.job_id)
        .join(StudentProfile, StudentProfile.student_id == Application.student_id)
        .order_by(Application.applied_at.desc(), Application.application_id.desc())
    )
    if status_filter is not None:
        query = query.where(Application.status == status_filter)
    if company_id is not None:
        query = query.where(Job.company_id == company_id)
    if drive_id is not None:
        query = query.where(Job.drive_id == drive_id)
    if department_id is not None:
        query = query.where(StudentProfile.department_id == department_id)

    passed = Counter(
        app_id
        for (app_id,) in db.execute(
            select(application_round.c.application_id).where(application_round.c.result == RoundResult.PASSED)
        )
    )
    rows = []
    for a in db.scalars(query):
        match = match_for(db, a)
        rows.append(
            ApplicationMonitorRow(
                application_id=a.application_id,
                student_id=a.student_id,
                student_name=a.student.full_name,
                department_code=a.student.department_code,
                job_id=a.job_id,
                job_title=a.job.title,
                company_name=a.job.company.name,
                drive_title=a.job.drive.title if a.job.drive else None,
                status=a.status,
                applied_at=a.applied_at,
                match_score=match.overall_score if match else None,
                rounds_passed=passed[a.application_id],
                offer_status=a.offer.status if a.offer else None,
            )
        )
    return rows


def _offer_rows(db: Session) -> list[PlacementOfferRow]:
    offers = db.scalars(select(Offer).order_by(Offer.created_at.desc(), Offer.offer_id.desc()))
    return [
        PlacementOfferRow(
            offer_id=o.offer_id,
            student_name=o.application.student.full_name,
            department_code=o.application.student.department_code,
            company_name=o.application.job.company.name,
            job_title=o.application.job.title,
            ctc_lpa=o.ctc_lpa,
            joining_date=o.joining_date,
            status=o.status,
            created_at=o.created_at,
        )
        for o in offers
    ]


@router.get("/offers", response_model=list[PlacementOfferRow])
def list_offers(db: Session = Depends(get_db)):
    """Every selection and offer, across all companies."""
    return _offer_rows(db)


# --- Dashboard and reports (FR-P6) --------------------------------------------


def _department_rows(db: Session, graduation_year: int | None = None) -> list[DepartmentReportRow]:
    return [
        DepartmentReportRow(
            department_code=row.code,
            department_name=row.name,
            students=row.students,
            placed=row.placed,
            placed_percent=row.placed_percent,
            offers=row.offers,
            highest_ctc_lpa=row.highest_ctc,
            average_ctc_lpa=row.average_ctc,
            median_ctc_lpa=row.median_ctc,
        )
        for row in department_stats(db, graduation_year)
    ]


@router.get("/overview", response_model=PlacementOverview)
def overview(db: Session = Depends(get_db)):
    """Everything the placement cell dashboard (mockup 4) shows, in one request."""
    season = current_season()
    drives = _drive_rows(db, season)
    today = date.today()
    pending = list(db.scalars(select(Job).where(Job.status == JobStatus.PENDING_APPROVAL)))
    oldest = min((j.created_at for j in pending), default=None)
    offers = list(db.scalars(select(Offer).where(Offer.status != OfferStatus.DECLINED)))
    ctcs = [o.ctc_lpa for o in offers if o.ctc_lpa is not None]
    statuses = Counter(s.value for s in db.scalars(select(Application.status)))

    oldest_days = None
    if oldest is not None:
        created = oldest if oldest.tzinfo else oldest.replace(tzinfo=UTC)
        oldest_days = (datetime.now(UTC) - created).days

    return PlacementOverview(
        season=season,
        registered_students=db.scalar(select(func.count()).select_from(StudentProfile)) or 0,
        departments=db.scalar(select(func.count()).select_from(Department)) or 0,
        active_drives=sum(1 for d in drives if d.status == DriveStatus.ACTIVE),
        drives_this_week=sum(
            1 for d in drives if d.drive_date is not None and today <= d.drive_date < today + timedelta(days=7)
        ),
        offers_made=len(offers),
        highest_ctc_lpa=max(ctcs) if ctcs else None,
        jobs_awaiting_approval=len(pending),
        oldest_pending_days=oldest_days,
        status_counts={s.value: statuses.get(s.value, 0) for s in ApplicationStatus},
        by_department=_department_rows(db),
        drives=drives,
    )


@router.get("/reports/departments", response_model=list[DepartmentReportRow])
def department_report(graduation_year: int | None = None, db: Session = Depends(get_db)):
    """Department-wise placement figures, optionally for one batch."""
    return _department_rows(db, graduation_year)


def _csv_response(filename: str, header: list[str], rows: list[list]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(["" if v is None else v for v in row] for row in rows)
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/departments.csv", response_class=Response)
def department_report_csv(graduation_year: int | None = None, db: Session = Depends(get_db)):
    """The department report as a CSV file (opens in Excel)."""
    rows = _department_rows(db, graduation_year)
    suffix = f"-{graduation_year}" if graduation_year else ""
    return _csv_response(
        f"placement-by-department{suffix}.csv",
        ["Department", "Name", "Students", "Placed", "Placed %", "Offers", "Highest CTC (LPA)", "Average CTC (LPA)", "Median CTC (LPA)"],
        [
            [r.department_code, r.department_name, r.students, r.placed, r.placed_percent, r.offers,
             r.highest_ctc_lpa, r.average_ctc_lpa, r.median_ctc_lpa]
            for r in rows
        ],
    )


@router.get("/reports/offers.csv", response_class=Response)
def offers_csv(db: Session = Depends(get_db)):
    """Every offer as a CSV file."""
    return _csv_response(
        "offers.csv",
        ["Student", "Department", "Company", "Job", "CTC (LPA)", "Joining date", "Status", "Recorded on"],
        [
            [o.student_name, o.department_code, o.company_name, o.job_title, o.ctc_lpa, o.joining_date,
             o.status.value, o.created_at.date()]
            for o in _offer_rows(db)
        ],
    )
