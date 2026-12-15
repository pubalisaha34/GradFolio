"""Administrator screens: enabling and disabling accounts, and departments."""

from app.models import Role
from tests.conftest import PASSWORD, login

ADMIN = "admin@test.dev"


def test_disable_and_enable_user(client, users):
    headers = login(client, ADMIN)
    student_id = users[Role.STUDENT].user_id
    assert client.put(f"/api/admin/users/{student_id}", headers=headers, json={"is_active": False}).status_code == 200
    # A disabled account cannot log in.
    assert client.post("/api/auth/login", data={"username": "student@test.dev", "password": PASSWORD}).status_code != 200
    client.put(f"/api/admin/users/{student_id}", headers=headers, json={"is_active": True})
    assert login(client, "student@test.dev")


def test_admin_cannot_disable_self(client, users):
    me = users[Role.ADMIN].user_id
    response = client.put(f"/api/admin/users/{me}", headers=login(client, ADMIN), json={"is_active": False})
    assert response.status_code == 409


def test_departments(client, users, department):
    headers = login(client, ADMIN)
    created = client.post("/api/admin/departments", headers=headers, json={"code": "cse", "name": "Computer Science"})
    assert created.status_code == 201
    assert created.json()["code"] == "CSE"
    assert client.post("/api/admin/departments", headers=headers, json={"code": "IT", "name": "Dup"}).status_code == 409
    dept_id = created.json()["department_id"]
    renamed = client.put(f"/api/admin/departments/{dept_id}", headers=headers, json={"code": "CSE", "name": "CSE dept"})
    assert renamed.json()["name"] == "CSE dept"

    # A department with students cannot be deleted.
    client.put("/api/students/me", headers=login(client, "student@test.dev"), json={"department_id": department.department_id})
    assert client.delete(f"/api/admin/departments/{department.department_id}", headers=headers).status_code == 409
    assert client.delete(f"/api/admin/departments/{dept_id}", headers=headers).status_code == 204
    rows = client.get("/api/admin/departments", headers=headers).json()
    assert [(r["code"], r["students"]) for r in rows] == [("IT", 1)]


def test_department_routes_are_admin_only(client, users):
    assert client.get("/api/admin/departments", headers=login(client, "tpo@test.dev")).status_code == 403
