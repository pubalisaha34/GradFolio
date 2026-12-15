"""Domain Readiness through the API: live results, snapshots, history and roles."""

from sqlalchemy import func, select

from app.models import Domain, DomainAssessment, DomainCompetency, Role
from tests.conftest import login


def _fill_profile(client, headers):
    client.put("/api/students/me", headers=headers, json={"skills": ["Python", "Java", "MySQL", "Linux"]})
    client.post("/api/students/me/projects", headers=headers, json={
        "title": "Placement portal", "description": "A REST API with role-based login", "tech_stack": "Python, FastAPI, PostgreSQL",
    })
    client.post("/api/students/me/certifications", headers=headers, json={
        "name": "AWS Certified Cloud Practitioner", "issuer": "Amazon Web Services",
    })


def test_student_sees_readiness_for_all_nine_domains(client, users):
    headers = login(client, "student@test.dev")
    _fill_profile(client, headers)
    response = client.get("/api/students/me/domain-readiness", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["domains"]) == 9
    assert "not a measure" in body["disclaimer"]
    scores = [d["score"] for d in body["domains"]]
    assert scores == sorted(scores, reverse=True)
    se = next(d for d in body["domains"] if d["slug"] == "software-engineering")
    assert se["score"] > 0
    backend = next(c for c in se["competencies"] if c["key"] == "backend")
    assert backend["evidence"][0]["label"] == "Placement portal"
    # Looking does not save anything.
    assert body["last_saved_at"] is None


def test_saving_a_snapshot_stores_one_row_per_domain(client, db, users):
    headers = login(client, "student@test.dev")
    _fill_profile(client, headers)
    response = client.post("/api/students/me/domain-readiness", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["last_saved_at"] is not None
    assert db.scalar(select(func.count()).select_from(DomainAssessment)) == 9
    # The domains tables mirror the config.
    assert db.scalar(select(func.count()).select_from(Domain)) == 9
    assert db.scalar(select(func.count()).select_from(DomainCompetency)) == 45

    # Saving again adds a new snapshot and reuses the same domain rows.
    client.post("/api/students/me/domain-readiness", headers=headers)
    assert db.scalar(select(func.count()).select_from(Domain)) == 9
    history = client.get("/api/students/me/domain-readiness/history", headers=headers).json()
    assert len(history) == 18
    assert history[0]["config_version"]


def test_frameworks_are_public_to_logged_in_users_only(client, users):
    assert client.get("/api/domains").status_code == 401
    body = client.get("/api/domains", headers=login(client, "recruiter@test.dev")).json()
    assert len(body["domains"]) == 9


def test_only_students_have_readiness(client, users):
    for email in ("recruiter@test.dev", "tpo@test.dev", "admin@test.dev"):
        assert client.get("/api/students/me/domain-readiness", headers=login(client, email)).status_code == 403
    assert client.get("/api/students/me/domain-readiness").status_code == 401
    assert users[Role.STUDENT]


def test_verifying_a_resume_saves_a_snapshot_that_uses_it(client, db, users):
    from tests.test_resumes_api import _upload, _verified_payload

    headers = login(client, "student@test.dev")
    uploaded = _upload(client, headers).json()
    payload = _verified_payload(uploaded["parsed_data"])
    response = client.put(f"/api/students/me/resumes/{uploaded['resume_id']}/verify", headers=headers, json=payload)
    assert response.status_code == 200, response.text

    rows = list(db.scalars(select(DomainAssessment)))
    assert len(rows) == 9
    assert {r.resume_id for r in rows} == {uploaded["resume_id"]}
    body = client.get("/api/students/me/domain-readiness", headers=headers).json()
    assert body["resume_id"] == uploaded["resume_id"]
    assert max(d["score"] for d in body["domains"]) > 0
