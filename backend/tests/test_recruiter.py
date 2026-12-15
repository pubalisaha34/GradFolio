"""Recruiter screens: company profile, ranked applicants, shortlisting, rounds and offers."""

from decimal import Decimal

import pytest

from app.models import (
    Application,
    Company,
    Department,
    Job,
    JobMatchResult,
    JobStatus,
    Notification,
    RecruiterProfile,
    Role,
    StudentProfile,
)
from tests.conftest import create_user, login


@pytest.fixture
def hiring(db):
    """Acme with a recruiter and a job with five applicants (three scored, one ineligible, one unscored);
    plus another company's job the Acme recruiter must never see."""
    dept = Department(code="IT", name="Information Technology")
    acme, other = Company(name="Acme"), Company(name="Other Co")
    recruiter = create_user(db, "hr@acme.dev", Role.RECRUITER)
    recruiter.recruiter_profile = RecruiterProfile(full_name="Acme HR", company=acme)
    job = Job(company=acme, title="SE", min_cgpa=Decimal("7.0"), status=JobStatus.OPEN)
    other_job = Job(company=other, title="Other job", status=JobStatus.OPEN)
    db.add_all([dept, job, other_job])
    db.commit()

    apps = {}
    for name, cgpa, score in [
        ("Asha", "8.5", "90"),
        ("Bina", "8.0", "75"),
        ("Chand", "7.5", "80"),
        ("Dev", "6.0", "95"),  # below the CGPA rule: never ranked, even with a high score
        ("Esha", "9.0", None),  # eligible, no match result yet
    ]:
        user = create_user(db, f"{name.lower()}@test.dev", Role.STUDENT, name)
        student: StudentProfile = user.student_profile
        student.cgpa, student.department = Decimal(cgpa), dept
        app = Application(job=job, student=student)
        if score:
            app.match = JobMatchResult(
                student_id=student.student_id,
                job_id=job.job_id,
                is_eligible=True,
                overall_score=Decimal(score),
                matched_skills=["Python"],
                missing_skills=[{"name": "Docker"}],
            )
        db.add(app)
        apps[name] = app
    other_student = create_user(db, "zed@test.dev", Role.STUDENT, "Zed").student_profile
    apps["Zed"] = Application(job=other_job, student=other_student)
    db.add(apps["Zed"])
    db.commit()
    return {"job": job, "other_job": other_job, "apps": apps}


def test_ranked_applicants(client, hiring):
    headers = login(client, "hr@acme.dev")
    body = client.get(f"/api/recruiter/jobs/{hiring['job'].job_id}/applicants", headers=headers).json()
    assert (body["total"], body["eligible"], body["ineligible"], body["scored"]) == (5, 4, 1, 3)
    order = [(a["full_name"], a["rank"], a["percentile"]) for a in body["applicants"]]
    # Ranked first, then eligible-but-unscored, then ineligible.
    assert order == [("Asha", 1, 100), ("Chand", 2, 50), ("Bina", 3, 0), ("Esha", None, None), ("Dev", None, None)]
    dev = body["applicants"][-1]
    assert dev["is_eligible"] is False and dev["match_score"] is None
    assert dev["ineligibility_reasons"]
    assert body["applicants"][0]["missing_skills"] == ["Docker"]


def test_recruiter_cannot_see_other_companies(client, hiring):
    headers = login(client, "hr@acme.dev")
    other = hiring["other_job"].job_id
    assert client.get(f"/api/recruiter/jobs/{other}/applicants", headers=headers).status_code == 404
    zed = hiring["apps"]["Zed"].application_id
    assert client.get(f"/api/recruiter/applications/{zed}", headers=headers).status_code == 404
    assert (
        client.put(f"/api/recruiter/applications/{zed}/status", headers=headers, json={"status": "shortlisted"}).status_code
        == 404
    )
    assert [j["title"] for j in client.get("/api/recruiter/jobs", headers=headers).json()] == ["SE"]


@pytest.mark.parametrize("role", [Role.STUDENT, Role.PLACEMENT_CELL, Role.ADMIN])
def test_recruiter_routes_are_recruiter_only(client, users, role):
    email = {Role.STUDENT: "student@test.dev", Role.PLACEMENT_CELL: "tpo@test.dev", Role.ADMIN: "admin@test.dev"}[role]
    assert client.get("/api/recruiter/overview", headers=login(client, email)).status_code == 403


def test_company_profile(client, hiring):
    headers = login(client, "hr@acme.dev")
    response = client.put(
        "/api/recruiter/company", headers=headers, json={"industry": "Software", "location": "Kolkata", "name": "Hacked"}
    )
    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["industry"], body["location"]) == ("Acme", "Software", "Kolkata")


def test_shortlist_notifies_and_eligibility_gate(client, db, hiring):
    headers = login(client, "hr@acme.dev")
    asha = hiring["apps"]["Asha"]
    response = client.put(
        f"/api/recruiter/applications/{asha.application_id}/status", headers=headers, json={"status": "shortlisted"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "shortlisted"
    db.expire_all()
    assert db.query(Notification).filter_by(user_id=asha.student.user_id).count() == 1

    # An ineligible applicant cannot be shortlisted, only rejected.
    dev = hiring["apps"]["Dev"].application_id
    url = f"/api/recruiter/applications/{dev}/status"
    assert client.put(url, headers=headers, json={"status": "shortlisted"}).status_code == 409
    assert client.put(url, headers=headers, json={"status": "rejected"}).status_code == 200
    # "withdrawn" belongs to the student.
    assert client.put(url, headers=headers, json={"status": "withdrawn"}).status_code == 422


def test_compare(client, hiring):
    headers = login(client, "hr@acme.dev")
    apps = hiring["apps"]
    ids = f"ids={apps['Bina'].application_id}&ids={apps['Asha'].application_id}"
    body = client.get(f"/api/recruiter/jobs/{hiring['job'].job_id}/compare?{ids}", headers=headers).json()
    assert [a["full_name"] for a in body] == ["Bina", "Asha"]
    assert body[1]["rank"] == 1
    # At least two, and only applicants of this job.
    one = f"ids={apps['Asha'].application_id}"
    assert client.get(f"/api/recruiter/jobs/{hiring['job'].job_id}/compare?{one}", headers=headers).status_code == 422
    zed = f"{one}&ids={apps['Zed'].application_id}"
    assert client.get(f"/api/recruiter/jobs/{hiring['job'].job_id}/compare?{zed}", headers=headers).status_code == 404


def test_rounds_and_offer(client, hiring):
    headers = login(client, "hr@acme.dev")
    job_id = hiring["job"].job_id
    asha = hiring["apps"]["Asha"].application_id

    created = client.post(f"/api/recruiter/jobs/{job_id}/rounds", headers=headers, json={"name": "Aptitude"})
    assert created.status_code == 201
    round_id = created.json()["round_id"]
    second = client.post(f"/api/recruiter/jobs/{job_id}/rounds", headers=headers, json={"name": "Technical"}).json()
    assert second["round_no"] == 2

    # Only shortlisted applicants can join a round.
    url = f"/api/recruiter/rounds/{round_id}/candidates"
    assert client.put(url, headers=headers, json={"application_id": asha}).status_code == 409
    client.put(f"/api/recruiter/applications/{asha}/status", headers=headers, json={"status": "shortlisted"})
    joined = client.put(url, headers=headers, json={"application_id": asha})
    assert joined.status_code == 200
    assert joined.json()["candidates"][0]["result"] == "scheduled"
    passed = client.put(url, headers=headers, json={"application_id": asha, "result": "passed"}).json()
    assert passed["candidates"][0]["result"] == "passed"

    detail = client.get(f"/api/recruiter/applications/{asha}", headers=headers).json()
    assert detail["status"] == "interviewing"
    assert [r["result"] for r in detail["rounds"]] == ["passed"]

    offer = client.post(
        f"/api/recruiter/applications/{asha}/offer", headers=headers, json={"ctc_lpa": "12.5", "joining_date": "2027-07-01"}
    )
    assert offer.status_code == 201
    assert offer.json()["ctc_lpa"] == "12.50"
    assert client.post(f"/api/recruiter/applications/{asha}/offer", headers=headers, json={}).status_code == 409
    offer_id = offer.json()["offer_id"]
    updated = client.put(f"/api/recruiter/offers/{offer_id}", headers=headers, json={"status": "accepted"}).json()
    assert updated["status"] == "accepted"

    overview = client.get("/api/recruiter/overview", headers=headers).json()
    assert overview["offers_accepted"] == 1
    assert client.get(f"/api/recruiter/applications/{asha}", headers=headers).json()["status"] == "selected"

    assert client.delete(f"/api/recruiter/rounds/{round_id}", headers=headers).status_code == 204
    assert len(client.get("/api/recruiter/rounds", headers=headers).json()) == 1


def test_no_match_scores_yet(client, db):
    """Before the matching engine runs, applicants are listed without ranks."""
    acme = Company(name="Acme")
    recruiter = create_user(db, "hr@acme.dev", Role.RECRUITER)
    recruiter.recruiter_profile = RecruiterProfile(full_name="HR", company=acme)
    job = Job(company=acme, title="SE", status=JobStatus.OPEN)
    student = create_user(db, "s@test.dev", Role.STUDENT, "S").student_profile
    db.add_all([job, Application(job=job, student=student)])
    db.commit()
    body = client.get(f"/api/recruiter/jobs/{job.job_id}/applicants", headers=login(client, "hr@acme.dev")).json()
    assert body["scored"] == 0
    assert body["applicants"][0]["rank"] is None and body["applicants"][0]["is_eligible"] is True
