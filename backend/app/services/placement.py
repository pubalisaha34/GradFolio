"""Business rules for the placement cell: drive eligibility, who counts as placed,
and the department-wise statistics behind the dashboard and reports (FR-P4 to FR-P6).
"""

from dataclasses import dataclass, field
from decimal import Decimal
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department, Offer, OfferStatus, PlacementDrive, StudentProfile

# An offer counts towards "placed" unless the student declined it.
PLACED_OFFER_STATUSES = {OfferStatus.EXTENDED, OfferStatus.ACCEPTED}


def check_drive_eligibility(student: StudentProfile, drive: PlacementDrive) -> list[str]:
    """Reasons the student fails the drive's institution-level rules. Empty = eligible.

    These rules are checked in addition to each job's own rules (app/services/eligibility.py).
    """
    reasons: list[str] = []
    if drive.eligible_departments:
        allowed = {d.department_id for d in drive.eligible_departments}
        if student.department_id not in allowed:
            codes = ", ".join(d.code for d in drive.eligible_departments)
            reasons.append(f"Only for {codes}")
    if drive.min_cgpa is not None:
        if student.cgpa is None:
            reasons.append("CGPA missing from profile")
        elif student.cgpa < drive.min_cgpa:
            reasons.append(f"CGPA below {drive.min_cgpa}")
    if drive.max_active_backlogs is not None and student.active_backlogs > drive.max_active_backlogs:
        reasons.append(f"More than {drive.max_active_backlogs} active backlogs")
    if drive.eligible_grad_year is not None and student.graduation_year != drive.eligible_grad_year:
        reasons.append(f"Only for the {drive.eligible_grad_year} batch")
    return reasons


def eligibility_summary(
    min_cgpa: Decimal | None,
    max_backlogs: int | None,
    grad_year: int | None,
    department_codes: list[str] | None = None,
) -> str:
    """A short, readable line such as "CGPA ≥ 7.0 · no active backlogs · IT / CSE · batch 2026"."""
    parts = []
    if min_cgpa is not None:
        text = f"{min_cgpa:.2f}"
        parts.append(f"CGPA ≥ {text[:-1] if text.endswith('0') else text}")  # 7.00 -> 7.0, 8.25 stays
    if max_backlogs is not None:
        parts.append("no active backlogs" if max_backlogs == 0 else f"at most {max_backlogs} active backlogs")
    if department_codes:
        parts.append(" / ".join(department_codes))
    if grad_year is not None:
        parts.append(f"batch {grad_year}")
    return " · ".join(parts) if parts else "Open to all"


def placed_offers(student: StudentProfile) -> list[Offer]:
    """The student's offers that count towards placement (not declined)."""
    return [
        a.offer for a in student.applications if a.offer is not None and a.offer.status in PLACED_OFFER_STATUSES
    ]


def best_ctc(offers: list[Offer]) -> Decimal | None:
    values = [o.ctc_lpa for o in offers if o.ctc_lpa is not None]
    return max(values) if values else None


@dataclass
class DepartmentStats:
    department_id: int | None
    code: str
    name: str
    students: int = 0
    placed: int = 0
    offers: int = 0
    ctcs: list[Decimal] = field(default_factory=list)

    @property
    def placed_percent(self) -> int:
        return round(100 * self.placed / self.students) if self.students else 0

    @property
    def highest_ctc(self) -> Decimal | None:
        return max(self.ctcs) if self.ctcs else None

    @property
    def average_ctc(self) -> Decimal | None:
        return round(sum(self.ctcs) / len(self.ctcs), 2) if self.ctcs else None

    @property
    def median_ctc(self) -> Decimal | None:
        return round(Decimal(median(self.ctcs)), 2) if self.ctcs else None


def department_stats(db: Session, graduation_year: int | None = None) -> list[DepartmentStats]:
    """One row per department (plus "Not set" for students without one), in code order.

    `graduation_year` limits the figures to one batch.
    """
    rows: dict[int | None, DepartmentStats] = {
        d.department_id: DepartmentStats(d.department_id, d.code, d.name)
        for d in db.scalars(select(Department).order_by(Department.code))
    }
    query = select(StudentProfile)
    if graduation_year is not None:
        query = query.where(StudentProfile.graduation_year == graduation_year)

    for student in db.scalars(query):
        row = rows.get(student.department_id)
        if row is None:
            row = rows.setdefault(None, DepartmentStats(None, "–", "Department not set"))
        row.students += 1
        offers = placed_offers(student)
        if offers:
            row.placed += 1
            row.offers += len(offers)
            ctc = best_ctc(offers)  # one value per placed student: their best offer
            if ctc is not None:
                row.ctcs.append(ctc)
    return list(rows.values())
