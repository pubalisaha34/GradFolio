"""Role-based access control: each role reaches only what it is allowed to."""

import pytest

from app.models import Role
from tests.conftest import PASSWORD, login

EMAILS = {
    Role.STUDENT: "student@test.dev",
    Role.RECRUITER: "recruiter@test.dev",
    Role.PLACEMENT_CELL: "tpo@test.dev",
    Role.ADMIN: "admin@test.dev",
}


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [(Role.STUDENT, 200), (Role.RECRUITER, 403), (Role.PLACEMENT_CELL, 403), (Role.ADMIN, 403)],
)
def test_only_students_reach_their_profile(client, users, role, expected_status):
    response = client.get("/api/students/me", headers=login(client, EMAILS[role]))
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [(Role.STUDENT, 403), (Role.RECRUITER, 403), (Role.PLACEMENT_CELL, 200), (Role.ADMIN, 200)],
)
def test_student_list_is_for_placement_cell_and_admin(client, users, role, expected_status):
    response = client.get("/api/students", headers=login(client, EMAILS[role]))
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [(Role.STUDENT, 403), (Role.RECRUITER, 403), (Role.PLACEMENT_CELL, 403), (Role.ADMIN, 200)],
)
def test_user_management_is_admin_only(client, users, role, expected_status):
    response = client.get("/api/admin/users", headers=login(client, EMAILS[role]))
    assert response.status_code == expected_status


def test_admin_creates_recruiter_with_company(client, users):
    headers = login(client, EMAILS[Role.ADMIN])
    response = client.post(
        "/api/admin/users",
        headers=headers,
        json={
            "email": "hr@acme.dev",
            "password": PASSWORD,
            "role": "recruiter",
            "full_name": "Acme HR",
            "company_name": "Acme Technologies",
        },
    )
    assert response.status_code == 201
    assert login(client, "hr@acme.dev")  # the new account can log in


def test_recruiter_needs_a_company(client, users):
    response = client.post(
        "/api/admin/users",
        headers=login(client, EMAILS[Role.ADMIN]),
        json={"email": "hr@x.dev", "password": PASSWORD, "role": "recruiter", "full_name": "HR"},
    )
    assert response.status_code == 422
