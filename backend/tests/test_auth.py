"""Registration, login and JWT handling."""

from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models import Role
from tests.conftest import PASSWORD, login


def test_password_hash_is_not_the_password():
    hashed = hash_password("secret-pass")
    assert hashed != "secret-pass"
    assert verify_password("secret-pass", hashed)
    assert not verify_password("wrong-pass", hashed)


def test_token_round_trip():
    payload = decode_access_token(create_access_token(42, "student"))
    assert payload["sub"] == "42"
    assert payload["role"] == "student"


def test_register_creates_student_with_profile(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "New@Test.dev", "password": PASSWORD, "full_name": "New Student"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "student"
    assert response.json()["email"] == "new@test.dev"  # stored in lower case

    headers = login(client, "new@test.dev")
    profile = client.get("/api/students/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["full_name"] == "New Student"


def test_register_rejects_duplicate_email(client, users):
    response = client.post(
        "/api/auth/register",
        json={"email": "student@test.dev", "password": PASSWORD, "full_name": "Again"},
    )
    assert response.status_code == 409


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/auth/register", json={"email": "a@test.dev", "password": "short", "full_name": "A"}
    )
    assert response.status_code == 422


def test_login_returns_token_and_role(client, users):
    response = client.post("/api/auth/login", data={"username": "tpo@test.dev", "password": PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "placement_cell"


def test_login_wrong_password(client, users):
    response = client.post("/api/auth/login", data={"username": "tpo@test.dev", "password": "nope-nope"})
    assert response.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_rejects_tampered_token(client, users):
    token = create_access_token(users[Role.STUDENT].user_id, "student")
    tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert response.status_code == 401


def test_me_rejects_expired_token(client, users):
    settings = get_settings()
    expired = jwt.encode(
        {"sub": str(users[Role.ADMIN].user_id), "role": "admin", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_inactive_user_cannot_log_in(client, db, users):
    users[Role.RECRUITER].is_active = False
    db.commit()
    response = client.post("/api/auth/login", data={"username": "recruiter@test.dev", "password": PASSWORD})
    assert response.status_code == 403
