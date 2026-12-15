"""Settings and storage used for online hosting (DEPLOY.md)."""

import pytest

from app.core.config import DEV_JWT_SECRET, Settings
from app.services.storage import DatabaseStorage
from tests.conftest import TestingSession


def test_hosted_database_urls_use_psycopg():
    for url in ("postgres://u:p@host/db?sslmode=require", "postgresql://u:p@host/db?sslmode=require"):
        assert Settings(database_url=url).database_url == "postgresql+psycopg://u:p@host/db?sslmode=require"
    assert Settings(database_url="sqlite://").database_url == "sqlite://"


def test_production_refuses_the_development_jwt_secret():
    with pytest.raises(RuntimeError):
        Settings(environment="production", jwt_secret_key=DEV_JWT_SECRET).check_production_settings()
    with pytest.raises(RuntimeError):
        Settings(environment="production", jwt_secret_key="short").check_production_settings()
    Settings(environment="production", jwt_secret_key="x" * 48).check_production_settings()
    Settings(environment="development").check_production_settings()  # laptops keep working


def test_database_storage_round_trip(db):
    storage = DatabaseStorage(TestingSession)
    storage.save("resumes/1/v1.pdf", b"%PDF-1 first")
    assert storage.load("resumes/1/v1.pdf") == b"%PDF-1 first"
    storage.save("resumes/1/v1.pdf", b"%PDF-1 replaced")  # saving the same key again replaces it
    assert storage.load("resumes/1/v1.pdf") == b"%PDF-1 replaced"
    storage.delete("resumes/1/v1.pdf")
    with pytest.raises(FileNotFoundError):
        storage.load("resumes/1/v1.pdf")
    storage.delete("resumes/1/v1.pdf")  # deleting twice is fine


def test_health_endpoints(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/health/db").json() == {"status": "ok", "database": "ok"}
