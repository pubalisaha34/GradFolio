"""Placement analytics for the placement cell (FR-P6): department and batch figures,
readiness by domain, the skills gap, drive funnels, students at risk with a one-click
nudge, and the same report as CSV and PDF downloads.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.domains.engine import load_frameworks
from app.domains.service import current_readiness
from app.models import Department, Role, StudentProfile
from app.schemas.analytics import (
    AnalyticsSummary,
    AtRiskStudent,
    DomainReadinessRow,
    DriveFunnel,
    NudgeIn,
    NudgeOut,
    PlacementAnalytics,
    SkillsGap,
)
from app.schemas.placement import DepartmentReportRow
from app.services import analytics
from app.services.analytics_report import analytics_csv, analytics_pdf
from app.services.notifications import notify_nudge

router = APIRouter(
    prefix="/placement", tags=["placement cell"], dependencies=[Depends(require_roles(Role.PLACEMENT_CELL))]
)


def build_analytics(
    db: Session,
    department_id: int | None = None,
    graduation_year: int | None = None,
    academic_year: str | None = None,
) -> PlacementAnalytics:
    if department_id is not None and db.get(Department, department_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown department")
    cohort = analytics.load_cohort(db, department_id, graduation_year)
    at_risk = analytics.students_at_risk(db, cohort)
    return PlacementAnalytics(
        cohort=cohort.label,
        generated_at=datetime.now(UTC),
        low_readiness_threshold=analytics.LOW_READINESS,
        summary=AnalyticsSummary(**analytics.summary(cohort), at_risk=len(at_risk)),
        departments=[
            DepartmentReportRow(
                department_code=r.code,
                department_name=r.name,
                students=r.students,
                placed=r.placed,
                placed_percent=r.placed_percent,
                offers=r.offers,
                highest_ctc_lpa=r.highest_ctc,
                average_ctc_lpa=r.average_ctc,
                median_ctc_lpa=r.median_ctc,
            )
            for r in analytics.department_rows(db, cohort)
        ],
        readiness=[DomainReadinessRow(**r) for r in analytics.readiness_by_domain(cohort)],
        skills=SkillsGap(**analytics.skills_gap(db, cohort)),
        funnels=[DriveFunnel(**f) for f in analytics.drive_funnels(db, cohort, academic_year)],
        at_risk=[
            AtRiskStudent(
                student_id=r["student"].student_id,
                full_name=r["student"].full_name,
                email=r["student"].email,
                roll_number=r["student"].roll_number,
                department_code=r["student"].department_code,
                graduation_year=r["student"].graduation_year,
                cgpa=float(r["student"].cgpa) if r["student"].cgpa is not None else None,
                best_domain=r["best_domain"],
                best_readiness=r["best_readiness"],
                applications=r["applications"],
                reasons=r["reasons"],
                last_nudged_at=r["last_nudged_at"],
            )
            for r in at_risk
        ],
    )


@router.get("/analytics", response_model=PlacementAnalytics)
def get_analytics(
    department_id: int | None = None,
    graduation_year: int | None = None,
    academic_year: str | None = None,
    db: Session = Depends(get_db),
):
    """Everything the analytics page shows, for one department and/or batch.

    `academic_year` (e.g. "2026-2027") limits the drive funnels to one season.
    """
    return build_analytics(db, department_id, graduation_year, academic_year)


def _file_name(report: PlacementAnalytics, extension: str) -> str:
    slug = report.cohort.lower().replace(",", "").replace(" ", "-")
    return f"placement-analytics-{slug}-{report.generated_at:%Y%m%d}.{extension}"


@router.get("/reports/analytics.csv", response_class=Response)
def analytics_report_csv(
    department_id: int | None = None,
    graduation_year: int | None = None,
    academic_year: str | None = None,
    db: Session = Depends(get_db),
):
    """The analytics report as one CSV file, one section after another (opens in Excel)."""
    report = build_analytics(db, department_id, graduation_year, academic_year)
    return Response(
        content=analytics_csv(report),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{_file_name(report, "csv")}"'},
    )


@router.get("/reports/analytics.pdf", response_class=Response)
def analytics_report_pdf(
    department_id: int | None = None,
    graduation_year: int | None = None,
    academic_year: str | None = None,
    db: Session = Depends(get_db),
):
    """The analytics report as a printable PDF."""
    report = build_analytics(db, department_id, graduation_year, academic_year)
    return Response(
        content=analytics_pdf(report),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_file_name(report, "pdf")}"'},
    )


@router.post("/analytics/nudge", response_model=NudgeOut)
def nudge_students(data: NudgeIn, db: Session = Depends(get_db)):
    """Send each chosen student an in-app reminder, worded for their situation."""
    ids = set(data.student_ids)
    students = list(db.scalars(select(StudentProfile).where(StudentProfile.student_id.in_(ids))))
    if len(students) != len(ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown student")
    config = load_frameworks()
    for student in students:
        result, _ = current_readiness(student, config)
        best = {"score": float(result["domains"][0]["score"])} if result["domains"] else None
        notify_nudge(db, student, analytics.risk_reasons(student, best), data.message)
    db.commit()
    return NudgeOut(notified=len(students))
