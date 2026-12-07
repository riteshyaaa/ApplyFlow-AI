from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.app.api.schemas import SessionPreferences
from backend.app.core.config import Settings, get_settings
from backend.app.database.connection import get_db
from backend.app.database.models import AnonymousSession, utcnow
from backend.app.services.sessions import SessionCreationLimiter, token_digest

pytestmark = pytest.mark.integration


def test_health_and_legacy_alias(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/healthz").json() == {"status": "ok"}


def test_health_independent_of_database(app):
    def broken_dependency():
        raise SQLAlchemyError("private dependency failure")
    app.dependency_overrides[get_db] = broken_dependency
    with TestClient(app, base_url="https://testserver") as browser:
        assert browser.get("/api/v1/health").status_code == 200


def test_readiness_checks_actual_database_schema(client):
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected", "schema": "current"}


def test_readiness_fails_safely_when_schema_unavailable(app):
    class BrokenDB:
        def execute(self, statement):
            raise SQLAlchemyError("secret connection information")
    app.dependency_overrides[get_db] = lambda: BrokenDB()
    with TestClient(app, base_url="https://testserver") as browser:
        result = browser.get("/api/v1/ready")
        assert result.status_code == 503
        assert result.json()["error"]["code"] == "NOT_READY"
        assert "secret" not in result.text


def test_foundation_is_metadata_not_execution(client):
    data = client.get("/api/v1/foundation").json()
    assert data["phase"] == 6
    assert data["workflow_enabled"] is True
    assert len(data["workflow_steps"]) == 8
    milestones = {milestone["phase"]: milestone for milestone in data["milestones"]}
    assert milestones[5]["status"] == "planned"
    assert milestones[6]["status"] == "available"
    assert all(m["status"] == "planned" for m in data["milestones"] if m["phase"] > 6)


def test_secure_cookie_and_hashed_storage(client, db):
    response = client.get("/api/v1/session")
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie
    token = client.cookies.get(get_settings().cookie_name)
    row = db.scalar(select(AnonymousSession).where(AnonymousSession.token_hash == token_digest(token)))
    assert row is not None
    assert row.token_hash != token
    assert "token_hash" not in response.json()


def test_session_persists_across_requests(client):
    first = client.get("/api/v1/session").json()
    second = client.get("/api/v1/session").json()
    assert first["id"] == second["id"]
    assert first["csrf_token"] == second["csrf_token"]


def test_preferences_persist_and_are_owner_isolated(client, app):
    owner = client.get("/api/v1/session").json()
    result = client.patch("/api/v1/session", json={"workspace_name": "Foundation test", "theme": "dark"}, headers={"X-CSRF-Token": owner["csrf_token"]})
    assert result.status_code == 200
    assert client.get("/api/v1/session").json()["workspace_name"] == "Foundation test"
    with TestClient(app, base_url="https://testserver") as other:
        foreign = other.get("/api/v1/session").json()
        assert foreign["id"] != owner["id"]
        assert foreign["workspace_name"] == "Personal workspace"
        assert other.patch("/api/v1/session", json={"workspace_name": "Not allowed"}, headers={"X-CSRF-Token": owner["csrf_token"]}).status_code == 403
        assert client.get("/api/v1/session").json()["workspace_name"] == "Foundation test"


def test_session_survives_new_application_instance(client, db):
    owner = client.get("/api/v1/session").json()
    from backend.app.main import create_app
    restarted = create_app()
    restarted.dependency_overrides[get_db] = lambda: db
    with TestClient(restarted, base_url="https://testserver") as browser:
        browser.cookies.update(client.cookies)
        assert browser.get("/api/v1/session").json()["id"] == owner["id"]


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_mutations_require_csrf(client, method):
    client.get("/api/v1/session")
    kwargs = {"json": {"theme": "dark"}} if method == "patch" else {}
    response = getattr(client, method)("/api/v1/session", **kwargs)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_REJECTED"


def test_invalid_or_missing_cookie_cannot_mutate(client):
    assert client.patch("/api/v1/session", json={"theme": "dark"}, headers={"X-CSRF-Token": "invalid"}).status_code == 401


def test_expired_session_is_replaced(client, db):
    old = client.get("/api/v1/session").json()
    row = db.get(AnonymousSession, old["id"])
    row.created_at = utcnow() - timedelta(days=9)
    row.expires_at = utcnow() - timedelta(days=1)
    db.commit()
    assert client.get("/api/v1/session").json()["id"] != old["id"]


def test_tampered_cookie_is_not_accepted(client):
    first = client.get("/api/v1/session").json()
    client.cookies.clear()
    client.cookies.set(get_settings().cookie_name, "invalid-cookie")
    assert client.get("/api/v1/session").json()["id"] != first["id"]


def test_owner_cannot_be_supplied_in_preferences(client):
    owner = client.get("/api/v1/session").json()
    result = client.patch("/api/v1/session", json={"owner_id": str(uuid4()), "theme": "dark"}, headers={"X-CSRF-Token": owner["csrf_token"]})
    assert result.status_code == 422
    assert "owner_id" not in result.json()["error"]


def test_delete_invalidates_session_and_resets_settings(client, db):
    owner = client.get("/api/v1/session").json()
    assert client.delete("/api/v1/session", headers={"X-CSRF-Token": owner["csrf_token"]}).json() == {"deleted": True}
    assert db.get(AnonymousSession, owner["id"]) is None
    fresh = client.get("/api/v1/session").json()
    assert fresh["id"] != owner["id"]
    assert fresh["workspace_name"] == "Personal workspace"


def test_cross_origin_mutation_rejected(client):
    owner = client.get("/api/v1/session").json()
    response = client.patch("/api/v1/session", json={"theme": "dark"}, headers={"Origin": "https://evil.example", "X-CSRF-Token": owner["csrf_token"]})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ORIGIN_REJECTED"


def test_request_size_limit(client):
    result = client.patch("/api/v1/session", content=b"x" * 33_000)
    assert result.status_code == 413


def test_chunked_request_size_limit(client):
    def chunks():
        yield b"x" * 20_000
        yield b"x" * 20_000
    response = client.patch("/api/v1/session", content=chunks())
    assert response.status_code == 413


def test_safe_errors_and_request_ids(client):
    result = client.get("/api/does-not-exist?secret=do-not-log")
    assert result.status_code == 404
    assert result.headers["X-Request-ID"] == result.json()["error"]["request_id"]
    assert result.headers["cache-control"] == "no-store"


def test_database_failure_is_sanitized(app):
    def broken_dependency():
        raise SQLAlchemyError("private-document-and-password")
    app.dependency_overrides[get_db] = broken_dependency
    with TestClient(app, base_url="https://testserver") as browser:
        result = browser.get("/api/v1/session")
        assert result.status_code == 503
        assert "private-document" not in result.text


def test_unexpected_failure_is_sanitized(app):
    def broken_dependency():
        raise RuntimeError("secret-material")
    app.dependency_overrides[get_db] = broken_dependency
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as browser:
        result = browser.get("/api/v1/session")
        assert result.status_code == 500
        assert result.json()["error"]["request_id"] == result.headers["X-Request-ID"]
        assert "secret-material" not in result.text


def test_session_creation_rate_limit(app):
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=get_settings().database_url, session_creation_limit=1)
    with TestClient(app, base_url="https://testserver") as browser:
        assert browser.get("/api/v1/session").status_code == 200
        browser.cookies.clear()
        assert browser.get("/api/v1/session").status_code == 429


def test_database_constraints_reject_invalid_theme(db):
    from backend.app.services.sessions import create_session
    row, _ = create_session(db, get_settings())
    row.theme = "invalid"
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_openapi_documents_foundation_endpoints(client):
    response = client.get("/api/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/session" in paths
    assert "/api/v1/runs" in paths
    assert "/api/v1/runs/{run_id}/events" in paths
    assert client.get("/api/docs").status_code == 200


def test_no_foreign_session_id_endpoint(client):
    owner = client.get("/api/v1/session").json()
    # Session APIs intentionally have no user-supplied ID or list endpoint.
    assert client.get(f"/api/v1/session/{owner['id']}").status_code == 404
