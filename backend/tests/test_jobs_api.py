"""Recruiter job postings, the student job list with match scores, and applying."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, JobMatchResult, Project, RecruiterProfile, Role
from tests.conftest import create_user, login


@pytest.fixture
def recruiter(db: Session) -> dict:
    user = create_user(db, "hr@acme.dev", Role.RECRUITER)
    user.recruiter_profile = RecruiterProfile(full_name="Hiring Lead", company=Company(name="Acme"))
    db.commit()
    return {"user": user}


@pytest.fixture
def student(db: Session, department) -> dict:
    user = create_user(db, "riya@test.dev", Role.STUDENT, "Riya Sen")
    profile = user.student_profile
    profile.department_id = department.department_id
    profile.cgpa = 8.2
    profile.graduation_year = 2026
    profile.projects.append(
        Project(title="Library API", description="REST API in Python with Flask and PostgreSQL",
                tech_stack="Flask, PostgreSQL, Docker")
    )
    db.commit()
    return {"user": user}


def job_form(**overrides) -> dict:
    form = {
        "title": "Backend Developer",
        "description": "Build REST APIs in Python with Django on PostgreSQL. Docker is a plus.",
        "location": "Kolkata",
        "ctc_lpa": "6.5",
        "status": "open",
        "required_skills": ["python", "Django", "PostgreSQL"],
        "preferred_skills": ["docker", "Python"],  # Python is already required, so it stays required
        "min_cgpa": "7.0",
        "max_active_backlogs": 0,
        "eligible_grad_year": 2026,
        "min_experience_months": 3,
        "preferred_certifications": ["AWS Cloud Practitioner"],
    }
    form.update(overrides)
    return form


def post_job(client: TestClient, **overrides) -> dict:
    response = client.post("/api/recruiter/jobs", json=job_form(**overrides), headers=login(client, "hr@acme.dev"))
    assert response.status_code == 201, response.text
    return response.json()


# --- Recruiter CRUD ------------------------------------------------------------------


def test_recruiter_creates_lists_edits_and_deletes_a_job(client, recruiter, department):
    headers = login(client, "hr@acme.dev")
    job = post_job(client, eligible_department_ids=[department.department_id])
    assert job["company_name"] == "Acme"
    assert job["required_skills"] == ["Python", "Django", "PostgreSQL"]  # normalised through the taxonomy
    assert job["preferred_skills"] == ["Docker"]
    assert [d["code"] for d in job["eligible_departments"]] == ["IT"]
    assert job["applicant_count"] == 0

    listed = client.get("/api/recruiter/jobs", headers=headers).json()
    assert [j["job_id"] for j in listed] == [job["job_id"]]

    edited = client.put(
        f"/api/recruiter/jobs/{job['job_id']}", json=job_form(title="Backend Engineer", required_skills=["Go"]),
        headers=headers,
    ).json()
    assert edited["title"] == "Backend Engineer" and edited["required_skills"] == ["Go"]
    assert edited["eligible_departments"] == []  # the whole form is replaced

    assert client.delete(f"/api/recruiter/jobs/{job['job_id']}", headers=headers).status_code == 204
    assert client.get(f"/api/recruiter/jobs/{job['job_id']}", headers=headers).status_code == 404


def test_recruiters_only_see_their_own_companys_jobs(client, db, recruiter):
    job = post_job(client)
    other = create_user(db, "hr@other.dev", Role.RECRUITER)
    other.recruiter_profile = RecruiterProfile(full_name="Other", company=Company(name="Other Co"))
    db.commit()
    headers = login(client, "hr@other.dev")
    assert client.get("/api/recruiter/jobs", headers=headers).json() == []
    assert client.get(f"/api/recruiter/jobs/{job['job_id']}", headers=headers).status_code == 404
    assert client.put(f"/api/recruiter/jobs/{job['job_id']}", json=job_form(), headers=headers).status_code == 404


def test_job_routes_check_roles(client, users, recruiter):
    student_headers = login(client, "student@test.dev")
    assert client.post("/api/recruiter/jobs", json=job_form(), headers=student_headers).status_code == 403
    # A recruiter account without a company cannot post.
    assert client.get("/api/recruiter/jobs", headers=login(client, "recruiter@test.dev")).status_code == 403
    assert client.get("/api/jobs", headers=login(client, "hr@acme.dev")).status_code == 403


def test_invalid_job_form_is_rejected(client, recruiter):
    headers = login(client, "hr@acme.dev")
    assert client.post("/api/recruiter/jobs", json=job_form(min_cgpa="11"), headers=headers).status_code == 422
    assert client.post("/api/recruiter/jobs", json=job_form(status="pending_approval"), headers=headers).status_code == 422
    response = client.post("/api/recruiter/jobs", json=job_form(eligible_department_ids=[999]), headers=headers)
    assert response.status_code == 422 and response.json()["detail"] == "Unknown department"


def test_skills_are_suggested_from_the_description(client, recruiter):
    response = client.post(
        "/api/recruiter/jobs/extract-skills",
        json={"description": "We use ReactJS, Node.js and MongoDB. Docker experience helps."},
        headers=login(client, "hr@acme.dev"),
    )
    assert response.json()["skills"] == ["Docker", "MongoDB", "Node.js", "React"]


# --- Students: list, detail, apply -----------------------------------------------------


def test_student_sees_eligibility_separately_from_the_match_score(client, recruiter, student, department):
    good = post_job(client)
    strict = post_job(client, title="Research Engineer", min_cgpa="9.0")
    draft = post_job(client, title="Not yet open", status="draft")

    cards = client.get("/api/jobs", headers=login(client, "riya@test.dev")).json()
    by_id = {c["job_id"]: c for c in cards}
    assert draft["job_id"] not in by_id  # drafts are hidden from students
    assert cards[0]["job_id"] == good["job_id"]  # eligible jobs come first

    assert by_id[good["job_id"]]["is_eligible"] is True
    assert 0 < float(by_id[good["job_id"]]["match_score"]) <= 100
    assert by_id[good["job_id"]]["matched_count"] == 2  # PostgreSQL and Docker (details in the next test)
    assert by_id[good["job_id"]]["partial_count"] == 2  # Python and Django, via Flask

    blocked = by_id[strict["job_id"]]
    assert blocked["is_eligible"] is False
    assert blocked["ineligibility_reasons"] == ["CGPA below 9.00"]
    assert blocked["match_score"] is None  # never scored


def test_job_detail_explains_the_match_and_stores_it(client, db, recruiter, student):
    job = post_job(client)
    detail = client.get(f"/api/jobs/{job['job_id']}", headers=login(client, "riya@test.dev")).json()
    match = detail["match"]
    # Flask (project) is related to Django; PostgreSQL and Docker come from the project's tech stack.
    assert [m["skill"] for m in match["matched_skills"]] == ["PostgreSQL", "Docker"]
    assert [p["skill"] for p in match["partial_skills"]] == ["Python", "Django"]  # Flask uses Python; Flask ~ Django
    assert match["missing_skills"] == []
    assert match["explanation"]["relevant_projects"][0]["title"] == "Library API"
    assert match["explanation"]["suggestions"]
    assert match["explanation"]["method"] == "lexical"
    assert detail["can_apply"] is True

    stored = db.scalars(select(JobMatchResult)).all()
    assert len(stored) == 1 and stored[0].is_eligible and stored[0].explanation["components"]


def test_department_rule_blocks_other_departments(client, db, recruiter, student):
    from app.models import Department

    ece = Department(code="ECE", name="Electronics")
    db.add(ece)
    db.commit()
    job = post_job(client, eligible_department_ids=[ece.department_id])
    detail = client.get(f"/api/jobs/{job['job_id']}", headers=login(client, "riya@test.dev")).json()
    assert detail["match"]["ineligibility_reasons"] == ["Only for ECE students"]
    assert detail["can_apply"] is False


def test_apply_freezes_a_match_snapshot_and_can_be_withdrawn(client, db, recruiter, student):
    job = post_job(client)
    headers = login(client, "riya@test.dev")

    response = client.post(f"/api/jobs/{job['job_id']}/apply", headers=headers)
    assert response.status_code == 201, response.text
    application = response.json()
    assert application["status"] == "applied" and application["match_score"] is not None

    # Applying twice is refused.
    again = client.post(f"/api/jobs/{job['job_id']}/apply", headers=headers)
    assert again.status_code == 409 and again.json()["detail"] == "You have already applied"

    # Looking at the job again writes a new result; the application keeps its snapshot.
    client.get(f"/api/jobs/{job['job_id']}", headers=headers)
    assert len(db.scalars(select(JobMatchResult)).all()) == 2

    listed = client.get("/api/students/me/applications", headers=headers).json()
    assert [a["job_title"] for a in listed] == ["Backend Developer"]

    withdrawn = client.post(f"/api/students/me/applications/{application['application_id']}/withdraw", headers=headers)
    assert withdrawn.json()["status"] == "withdrawn"
    # A withdrawn application can be submitted again.
    assert client.post(f"/api/jobs/{job['job_id']}/apply", headers=headers).json()["status"] == "applied"

    recruiter_view = client.get(f"/api/recruiter/jobs/{job['job_id']}", headers=login(client, "hr@acme.dev")).json()
    assert recruiter_view["applicant_count"] == 1
    # A job with applicants cannot be deleted, only closed.
    assert client.delete(f"/api/recruiter/jobs/{job['job_id']}", headers=login(client, "hr@acme.dev")).status_code == 409


def test_cannot_apply_when_ineligible_closed_or_past_deadline(client, recruiter, student):
    headers = login(client, "riya@test.dev")
    strict = post_job(client, min_cgpa="9.5")
    late = post_job(client, application_deadline=str(date.today() - timedelta(days=1)))
    closed = post_job(client, status="closed")

    assert client.post(f"/api/jobs/{strict['job_id']}/apply", headers=headers).json()["detail"] == (
        "You do not meet the eligibility criteria"
    )
    assert client.post(f"/api/jobs/{late['job_id']}/apply", headers=headers).json()["detail"] == (
        "The application deadline has passed"
    )
    assert client.post(f"/api/jobs/{closed['job_id']}/apply", headers=headers).status_code == 404


def test_dashboard_shows_match_scores(client, recruiter, student):
    post_job(client)
    dashboard = client.get("/api/students/me/dashboard", headers=login(client, "riya@test.dev")).json()
    assert dashboard["open_jobs"][0]["match_score"] is not None
