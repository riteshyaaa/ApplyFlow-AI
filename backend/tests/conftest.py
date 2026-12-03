import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.connection import get_db, get_engine
from backend.app.main import create_app


@pytest.fixture
def db():
    # Real PostgreSQL, no SQLite substitutes. Roll back all test data; no schema
    # mutation or truncation, and never touch real browser sessions.
    connection = get_engine().connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def app(db):
    instance = create_app()
    instance.dependency_overrides[get_db] = lambda: db
    return instance


@pytest.fixture
def client(app):
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as browser:
        yield browser
