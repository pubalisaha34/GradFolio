"""Placement cell screens: students, companies, drives, monitoring and reports."""

from decimal import Decimal

import pytest

from app.models import (
    Application,
    PlacementDrive,
    RecruiterProfile,
    ApplicationStatus,
    Company,
    Department,
    Job,
    JobStatus,
    Offer,
    OfferStatus,
    Role,
)
from tests.conftest import PASSWORD, create_user, login

TPO = "tpo@test.dev"


@pytest.fixture
def season(db, users):
    """Two departments, three students (one placed), one company with two jobs."""
    it, me = Department(code="IT", name="Information Technology"), Department(code="ME", name="Mechanical")
    acme = Company(name="Acme")
    jobs = [Job(company=acme, title="SE", status=JobStatus.OPEN), Job(company=acme, title="Pending", status=JobStatus.PENDING_APPROVAL)]
    db.add_all([it, me, *jobs])
    db.commit()
    students = {}
    for name, dept, cgpa, backlogs in [("Asha", it, "8.5", 0), ("Bina", it, "6.0", 0), ("Chand", me, "7.5", 2)]:
        s = create_user(db, f"{name.lower()}@test.dev", Role.STUDENT, name).student_profile
        s.department, s.cgpa, s.active_backlogs, s.graduation_year = dept, Decimal(cgpa), backlogs, 2026
        students[name] = s
    placed = Application(job=jobs[0], student=students["Asha"], status=ApplicationStatus.SELECTED)
    placed.offer = Offer(ctc_lpa=Decimal("10"), status=OfferStatus.ACCEPTED)
    declined = Application(job=jobs[0], student=students["Chand"], status=ApplicationStatus.SELECTED)
    declined.offer = Offer(ctc_lpa=Decimal("6"), status=OfferStatus.DECLINED)  # declined: not placed
    db.add_all([placed, declined, Application(job=jobs[0], student=students["Bina"])])
    db.commit()
    return {"it": it, "me": me, "acme": acme, "jobs": jobs, "students": students}


@pytest.mark.parametrize("email", ["student@test.dev", "recruiter@test.dev", "admin@test.dev"])
def test_placement_routes_are_tpo_only(client, users, email):
    assert client.get("/api/placement/overview", headers=login(client, email)).status_code == 403


def test_overview(client, season):
    body = client.get("/api/placement/overview", headers=login(client, TPO)).json()
    assert body["registered_students"] == 4  # three here + the "users" fixture's student
    assert body["offers_made"] == 1  # declined offers do not count
    assert body["highest_ctc_lpa"] == "10.00"
    assert body["jobs_awaiting_approval"] == 1
    it = next(r for r in body["by_department"] if r["department_code"] == "IT")
    assert (it["students"], it["placed"], it["placed_percent"]) == (2, 1, 50)
    me = next(r for r in body["by_department"] if r["department_code"] == "ME")
    assert me["placed"] == 0


def test_student_filters_and_verification(client, season):
    headers = login(client, TPO)
    placed = client.get("/api/placement/students?placed=true", headers=headers).json()
    assert [s["full_name"] for s in placed] == ["Asha"]
    it_only = client.get(f"/api/placement/students?department_id={season['it'].department_id}", headers=headers).json()
    assert {s["full_name"] for s in it_only} == {"Asha", "Bina"}
    assert [s["full_name"] for s in client.get("/api/placement/students?q=chan", headers=headers).json()] == ["Chand"]

    bina = season["students"]["Bina"].student_id
    updated = client.put(f"/api/placement/students/{bina}", headers=headers, json={"cgpa": "7.2", "records_verified": True})
    assert updated.status_code == 200
    assert (updated.json()["cgpa"], updated.json()["records_verified"]) == ("7.20", True)
    assert len(client.get("/api/placement/students?verified=true", headers=headers).json()) == 1
    assert client.put(f"/api/placement/students/{bina}", headers=headers, json={"department_id": 999}).status_code == 422


def test_companies_and_recruiters(client, season):
    headers = login(client, TPO)
    created = client.post("/api/placement/companies", headers=headers, json={"name": "Zenith", "industry": "AI"})
    assert created.status_code == 201
    assert client.post("/api/placement/companies", headers=headers, json={"name": "zenith"}).status_code == 409
    company_id = created.json()["company_id"]
    with_recruiter = client.post(
        f"/api/placement/companies/{company_id}/recruiters",
        headers=headers,
        json={"email": "hr@zenith.dev", "password": PASSWORD, "full_name": "Zenith HR"},
    )
    assert with_recruiter.status_code == 201
    assert with_recruiter.json()["recruiters"][0]["email"] == "hr@zenith.dev"
    assert login(client, "hr@zenith.dev")  # the recruiter can log in and lands on their company
    acme = next(c for c in client.get("/api/placement/companies", headers=headers).json() if c["name"] == "Acme")
    assert (acme["jobs"], acme["offers"]) == (2, 2)


def test_drive_eligibility_and_jobs(client, db, season):
    headers = login(client, TPO)
    body = {
        "company_id": season["acme"].company_id,
        "title": "Acme drive",
        "academic_year": "2026-2027",
        "status": "active",
        "min_cgpa": "7.0",
        "max_active_backlogs": 0,
        "department_ids": [season["it"].department_id],
    }
    created = client.post("/api/placement/drives", headers=headers, json=body)
    assert created.status_code == 201, created.text
    drive = created.json()
    # IT only, CGPA >= 7, no backlogs: of the season's students only Asha passes.
    assert drive["eligible_students"] == 1
    assert drive["eligibility"] == "CGPA ≥ 7.0 · no active backlogs · IT"

    se = season["jobs"][0]
    attached = client.put(f"/api/placement/drives/{drive['drive_id']}/jobs", headers=headers, json={"job_ids": [se.job_id]})
    assert attached.status_code == 200
    assert (attached.json()["applied"], attached.json()["offers"], attached.json()["stage"]) == (3, 2, "Offers made")

    # Another company's job cannot be attached.
    foreign_job = Job(company=Company(name="Foreign"), title="X")
    db.add(foreign_job)
    db.commit()
    bad = client.put(
        f"/api/placement/drives/{drive['drive_id']}/jobs", headers=headers, json={"job_ids": [foreign_job.job_id]}
    )
    assert bad.status_code == 422

    # Active drives cannot be deleted; drafts can.
    assert client.delete(f"/api/placement/drives/{drive['drive_id']}", headers=headers).status_code == 409
    assert client.post("/api/placement/drives", headers=headers, json={**body, "academic_year": "2026"}).status_code == 422


def test_drive_rules_apply_to_recruiter_ranking(client, db, season):
    """A job in a drive also applies the drive's rules when the recruiter views applicants."""
    hr = create_user(db, "hr@acme.dev", Role.RECRUITER)
    hr.recruiter_profile = RecruiterProfile(full_name="HR", company=season["acme"])
    drive = PlacementDrive(company=season["acme"], title="D", academic_year="2026-2027", eligible_departments=[season["me"]])
    db.add(drive)
    season["jobs"][0].drive = drive
    db.commit()
    body = client.get(f"/api/recruiter/jobs/{season['jobs'][0].job_id}/applicants", headers=login(client, "hr@acme.dev")).json()
    reasons = {a["full_name"]: a["ineligibility_reasons"] for a in body["applicants"]}
    assert reasons["Asha"] == ["Only for ME"]
    assert reasons["Chand"] == []


def test_monitoring_and_reports(client, season):
    headers = login(client, TPO)
    rows = client.get("/api/placement/applications", headers=headers).json()
    assert len(rows) == 3
    selected = client.get("/api/placement/applications?status=selected", headers=headers).json()
    assert {r["student_name"] for r in selected} == {"Asha", "Chand"}
    offers = client.get("/api/placement/offers", headers=headers).json()
    assert {o["status"] for o in offers} == {"accepted", "declined"}

    csv = client.get("/api/placement/reports/departments.csv", headers=headers)
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    lines = csv.text.strip().splitlines()
    assert lines[0].startswith("Department,Name,Students,Placed")
    assert any(line.startswith("IT,Information Technology,2,1,50,1,10.00") for line in lines)
    assert "Asha" in client.get("/api/placement/reports/offers.csv", headers=headers).text
    batch = client.get("/api/placement/reports/departments?graduation_year=2030", headers=headers).json()
    assert all(r["students"] == 0 for r in batch)
