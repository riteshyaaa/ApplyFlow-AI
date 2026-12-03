import pytest
from pydantic import ValidationError

from backend.app.api.schemas import SessionPreferences
from backend.app.core.config import Settings
from backend.app.services.sessions import SessionCreationLimiter, token_digest


@pytest.mark.parametrize("payload", [
    {"theme": "invalid"}, {"workspace_name": ""}, {"workspace_name": " "},
    {"workspace_name": "x" * 81}, {"workspace_name": "bad\nname"},
    {"workspace_name": None}, {"theme": None}, {"owner_id": "attacker"},
])
def test_preferences_validation(payload):
    with pytest.raises(ValidationError):
        SessionPreferences(**payload)


def test_preferences_trim_whitespace_and_allow_omission():
    assert SessionPreferences(workspace_name="  My workspace  ").workspace_name == "My workspace"
    assert SessionPreferences().model_dump(exclude_unset=True) == {}


@pytest.mark.parametrize("url", ["sqlite:///temp.db", "not-a-url", "mysql://localhost/db"])
def test_only_postgres_configuration(url):
    with pytest.raises(ValidationError):
        Settings(database_url=url)


def test_settings_bound_port_and_expiry():
    for fields in ({"port": 0}, {"session_days": 0}, {"session_days": 40}):
        with pytest.raises(ValidationError):
            Settings(database_url="postgresql:///unit", **fields)


def test_cookie_defaults_are_secure():
    assert Settings(database_url="postgresql:///unit").cookie_name.startswith("__Host-")


def test_token_hash_not_plaintext():
    assert token_digest("example-test-token") != "example-test-token"
    assert len(token_digest("example-test-token")) == 64


def test_rate_limiter_separates_addresses():
    limiter = SessionCreationLimiter()
    assert limiter.allow("first", 1)
    assert not limiter.allow("first", 1)
    assert limiter.allow("second", 1)
