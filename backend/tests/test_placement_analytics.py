"""Placement analytics: summary, readiness, skills gap, drive funnel, students at risk,
nudges and the CSV / PDF exports."""

from decimal import Decimal

import pytest

from app.models import (
    Application,
    ApplicationStatus,
    Company,
    Department,
    DriveStatus,
    Job,
    JobRequirement,
    JobStatus,
    Notification,
    Offer,
    OfferStatus,
    PlacementDrive,
    Project,
    RequirementType,
    Role,
    Skill,
)
from tests.conftest import create_user, login

TPO = "tpo@test.dev"


@pytest.fixture
def cohort(db, users):
    """IT: Asha (placed, strong profile), Bina (applied, thin profile), Dev (no applications).
    ME: Chand (offer declined, all else rejected)."""
    it, me = Department(code="IT", name="Information Technology"), Department(code="ME", name="Mechanical")
    python, sql, docker = Skill(canonical_name="Python"), Skill(canonical_name="SQL"), Skill(canonical_name="Docker")
    acme = Company(name="Acme")
    drive = PlacementDrive(company=acme, title="Acme campus drive", academic_year="2026-2027",
                           status=DriveStatus.ACTIVE, eligible_departments=[it])
    se = Job(company=acme, title="SE", status=JobStatus.OPEN, drive=drive)
    se.requirements = [JobRequirement(skill=python, requirement_type=RequirementType.REQUIRED),
                       JobRequirement(skill=sql, requirement_type=RequirementType.PREFERRED)]
    ops = Job(company=acme, title="Ops", status=JobStatus.OPEN)
    ops.requirements = [JobRequirement(skill=docker), JobRequirement(skill=python)]
    draft = Job(company=acme, title="Draft", status=JobStatus.DRAFT)
    draft.requirements = [JobRequirement(skill=sql)]
    db.add_all([it, me, drive, se, ops, draft])
    db.commit()

    students = {}
    for name, dept, batch in [("Asha", it, 2026), ("Bina", it, 2026), ("Dev", it, 2027), ("Chand", me, 2026)]:
        s = create_user(db, f"{name.lower()}@test.dev", Role.STUDENT, name).student_profile
        s.department, s.cgpa, s.graduation_year = dept, Decimal("7.5"), batch
        students[name] = s
    asha = students["Asha"]
    asha.skills = [python, sql, docker]
    asha.projects = [Project(title="Inventory service", description="REST API in Python with SQL and Docker",
                             tech_stack="Python, Flask, PostgreSQL, Docker", skills=[python, sql, docker])]
    students["Bina"].skills = [python]

    placed = Application(job=se, student=asha, status=ApplicationStatus.SELECTED)
    placed.offer = Offer(ctc_lpa=Decimal("9"), status=OfferStatus.ACCEPTED)
    declined = Application(job=ops, student=students["Chand"], status=ApplicationStatus.SELECTED)
    declined.offer = Offer(ctc_lpa=Decimal("5"), status=OfferStatus.DECLINED)
    db.add_all([placed, declined, Application(job=se, student=students["Bina"], status=ApplicationStatus.SHORTLISTED)])
    db.commit()
    return {"it": it, "me": me, "drive": drive, "students": students}


def _get(client, path="/api/placement/analytics", **params):
    response = client.get(path, params=params, headers=login(client, TPO))
    assert response.status_code == 200, response.text
    return response


@pytest.mark.parametrize("email", ["student@test.dev", "recruiter@test.dev", "admin@test.dev"])
def test_analytics_is_tpo_only(client, users, email):
    headers = login(client, email)
    assert client.get("/api/placement/analytics", headers=headers).status_code == 403
    assert client.post("/api/placement/analytics/nudge", json={"student_ids": [1]}, headers=headers).status_code == 403


def test_summary_and_departments_for_a_department(client, cohort):
    body = _get(client, department_id=cohort["it"].department_id).json()
    assert body["cohort"] == "IT, all batches"
    assert body["summary"]["students"] == 3
    assert body["summary"]["placed"] == 1
    assert body["summary"]["placement_rate"] == 33
    assert [d["department_code"] for d in body["departments"]] == ["IT"]


def test_batch_filter(client, cohort):
    body = _get(client, graduation_year=2026).json()
    assert body["summary"]["students"] == 3  # Asha, Bina, Chand
    assert body["cohort"] == "All departments, batch 2026"


def test_readiness_by_domain_uses_student_evidence(client, cohort):
    body = _get(client, department_id=cohort["it"].department_id).json()
    readiness = body["readiness"]
    assert len(readiness) >= 9  # every configured domain
    assert readiness == sorted(readiness, key=lambda r: -r["average_score"])
    assert readiness[0]["average_score"] > 0
    assert sum(r["best_fit_students"] for r in readiness) >= 1


def test_skills_gap(client, cohort):
    skills = _get(client, department_id=cohort["it"].department_id).json()["skills"]
    assert skills["jobs_considered"] == 2  # the draft job does not count
    python = next(r for r in skills["in_demand"] if r["skill"] == "Python")
    assert (python["jobs"], python["jobs_percent"], python["required_in"]) == (2, 100, 2)  # both jobs require it (required is the default)
    assert (python["students"], python["students_percent"]) == (2, 67)
    assert python["gap"] == 33
    assert skills["in_demand"][0]["skill"] == "Python"
    assert skills["common"][0]["skill"] == "Python"


def test_drive_funnel(client, cohort):
    funnels = _get(client).json()["funnels"]
    assert funnels[0]["title"] == "All drives"
    drive = next(f for f in funnels if f["drive_id"] == cohort["drive"].drive_id)
    # Eligible: the three IT students. Asha and Bina applied and were shortlisted, Asha got the offer.
    assert [drive[k] for k in ("eligible", "applied", "shortlisted", "interviewed", "offered")] == [3, 2, 2, 1, 1]


def test_students_at_risk(client, cohort):
    at_risk = {r["full_name"]: r for r in _get(client).json()["at_risk"]}
    assert "Asha" not in at_risk  # placed
    assert "No applications yet" in at_risk["Dev"]["reasons"]
    assert "All applications rejected" not in at_risk["Chand"]["reasons"]  # still SELECTED, just declined
    assert any(r.startswith("Low readiness") for r in at_risk["Bina"]["reasons"])
    assert at_risk["Dev"]["last_nudged_at"] is None


def test_nudge_sends_a_notification(client, db, cohort):
    dev = cohort["students"]["Dev"]
    headers = login(client, TPO)
    response = client.post("/api/placement/analytics/nudge", json={"student_ids": [dev.student_id]}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json() == {"notified": 1}
    note = db.query(Notification).filter_by(user_id=dev.user_id, type="placement_nudge").one()
    assert note.link == "/student/jobs"
    assert "no active applications" in note.message
    # The at-risk list now shows when the student was nudged.
    row = next(r for r in _get(client).json()["at_risk"] if r["full_name"] == "Dev")
    assert row["last_nudged_at"] is not None


def test_nudge_with_custom_message_and_unknown_student(client, db, cohort):
    bina = cohort["students"]["Bina"]
    headers = login(client, TPO)
    body = {"student_ids": [bina.student_id], "message": "Please meet the TPO on Friday."}
    assert client.post("/api/placement/analytics/nudge", json=body, headers=headers).status_code == 200
    note = db.query(Notification).filter_by(user_id=bina.user_id, type="placement_nudge").one()
    assert note.message == "Please meet the TPO on Friday."
    assert note.link == "/student/readiness"  # Bina has a live application, so the gap is readiness
    bad = client.post("/api/placement/analytics/nudge", json={"student_ids": [99999]}, headers=headers)
    assert bad.status_code == 404


def test_csv_export(client, cohort):
    response = _get(client, "/api/placement/reports/analytics.csv", graduation_year=2026)
    assert response.headers["content-type"].startswith("text/csv")
    assert "batch-2026" in response.headers["content-disposition"]
    text = response.text
    for section in ("Summary", "Placement by department", "Readiness by domain", "Skills in demand",
                    "Drive funnel", "Students at risk"):
        assert section in text
    assert "Acme campus drive" in text


def test_pdf_export(client, cohort):
    response = _get(client, "/api/placement/reports/analytics.pdf")
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    import pymupdf

    text = "".join(page.get_text() for page in pymupdf.open(stream=response.content, filetype="pdf"))
    assert "Placement analytics" in text and "Students at risk" in text and "Python" in text


def test_unknown_department(client, cohort):
    response = client.get("/api/placement/analytics", params={"department_id": 999}, headers=login(client, TPO))
    assert response.status_code == 404
