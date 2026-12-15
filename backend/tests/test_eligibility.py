"""The eligibility gate rules, tested without the database or the API."""

from decimal import Decimal

from app.models import Job, StudentProfile
from app.services.eligibility import check_eligibility


def make_student(**overrides) -> StudentProfile:
    values = {"full_name": "S", "cgpa": Decimal("8.0"), "active_backlogs": 0, "graduation_year": 2026}
    values.update(overrides)
    return StudentProfile(**values)


def test_no_criteria_means_eligible():
    assert check_eligibility(make_student(), Job(title="Any")) == []


def test_cgpa_rule():
    job = Job(title="J", min_cgpa=Decimal("8.5"))
    assert check_eligibility(make_student(cgpa=Decimal("8.5")), job) == []
    assert check_eligibility(make_student(cgpa=Decimal("8.4")), job) == ["CGPA below 8.5"]
    assert check_eligibility(make_student(cgpa=None), job) == ["CGPA missing from profile"]


def test_backlog_and_batch_rules():
    job = Job(title="J", max_active_backlogs=0, eligible_grad_year=2026)
    reasons = check_eligibility(make_student(active_backlogs=2, graduation_year=2027), job)
    assert reasons == ["More than 0 active backlogs", "Only for the 2026 batch"]
