"""Student profile API and dashboard."""

from app.models import Role
from tests.conftest import create_user, login


def test_update_profile(client, users, department):
    headers = login(client, "student@test.dev")
    response = client.put(
        "/api/students/me",
        headers=headers,
        json={
            "department_id": department.department_id,
            "roll_number": "IT001",
            "cgpa": "8.4",
            "graduation_year": 2026,
            "skills": ["Python", "sql", "Python", "  React  "],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["department"]["code"] == "IT"
    assert body["cgpa"] == "8.40"
    # Duplicates removed, spaces trimmed, known spellings normalised ("sql" -> "SQL"), sorted by name.
    assert [s["canonical_name"] for s in body["skills"]] == ["Python", "React", "SQL"]
    # Fields not sent are left alone.
    assert body["full_name"] == "Riya Sen"


def test_skills_are_shared_not_duplicated(client, db, users):
    create_user(db, "other@test.dev", Role.STUDENT)
    client.put("/api/students/me", headers=login(client, "student@test.dev"), json={"skills": ["Python"]})
    response = client.put("/api/students/me", headers=login(client, "other@test.dev"), json={"skills": ["PYTHON"]})
    # The second student reuses the existing "Python" skill.
    assert response.json()["skills"][0]["canonical_name"] == "Python"


def test_profile_validation(client, users):
    headers = login(client, "student@test.dev")
    assert client.put("/api/students/me", headers=headers, json={"cgpa": "11"}).status_code == 422
    assert client.put("/api/students/me", headers=headers, json={"active_backlogs": -1}).status_code == 422
    assert client.put("/api/students/me", headers=headers, json={"department_id": 999}).status_code == 422


def test_roll_number_must_be_unique(client, db, users):
    create_user(db, "other@test.dev", Role.STUDENT)
    client.put("/api/students/me", headers=login(client, "student@test.dev"), json={"roll_number": "IT001"})
    response = client.put("/api/students/me", headers=login(client, "other@test.dev"), json={"roll_number": "IT001"})
    assert response.status_code == 409


def test_add_and_delete_project(client, users):
    headers = login(client, "student@test.dev")
    created = client.post("/api/students/me/projects", headers=headers, json={"title": "GradFolio"})
    assert created.status_code == 201
    project_id = created.json()["project_id"]

    assert len(client.get("/api/students/me", headers=headers).json()["projects"]) == 1
    assert client.delete(f"/api/students/me/projects/{project_id}", headers=headers).status_code == 204
    assert client.get("/api/students/me", headers=headers).json()["projects"] == []


def test_cannot_delete_another_students_item(client, db, users):
    create_user(db, "other@test.dev", Role.STUDENT)
    mine = client.post(
        "/api/students/me/certifications", headers=login(client, "student@test.dev"), json={"name": "Cert"}
    ).json()
    response = client.delete(
        f"/api/students/me/certifications/{mine['certification_id']}", headers=login(client, "other@test.dev")
    )
    assert response.status_code == 404


def test_experience_dates_are_checked(client, users):
    response = client.post(
        "/api/students/me/experiences",
        headers=login(client, "student@test.dev"),
        json={"organization": "Acme", "role_title": "Intern", "start_date": "2025-06-01", "end_date": "2025-01-01"},
    )
    assert response.status_code == 422


def test_dashboard(client, users, open_jobs):
    headers = login(client, "student@test.dev")
    client.put("/api/students/me", headers=headers, json={"cgpa": "8.0", "skills": ["Python", "SQL", "Git"]})

    response = client.get("/api/students/me/dashboard", headers=headers)
    assert response.status_code == 200
    body = response.json()

    assert body["full_name"] == "Riya Sen"
    # CGPA and skills are filled: 2 of the 8 completeness items.
    assert body["profile_completeness"]["score"] == 25
    assert "Department" in body["profile_completeness"]["missing"]
    # Scores are not computed yet in this version.
    assert body["resume_quality_score"] is None
    assert body["active_applications"] == 0

    # Only open jobs are listed, eligible first.
    jobs = body["open_jobs"]
    assert [j["title"] for j in jobs] == ["Software Engineer", "ML Engineer"]
    assert jobs[0]["is_eligible"] is True
    assert jobs[1]["is_eligible"] is False
    assert jobs[1]["ineligibility_reasons"] == ["CGPA below 9.00"]
