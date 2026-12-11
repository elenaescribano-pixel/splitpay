"""Shared test setup: every test gets its own empty database.

By default it is a SQLite database in memory, so `uv run pytest` needs no setup.
If TEST_DATABASE_URL is set (CI sets it to PostgreSQL), the tests use that database.
The real splitpay.db file is never touched by the tests.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from splitpay.db import Base, get_session
from splitpay.main import app

# Where the test database is. Empty means SQLite in memory, as before.
# We use TEST_DATABASE_URL and not DATABASE_URL, so that having DATABASE_URL
# set for the app never makes the tests drop the tables of the real database.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")


@pytest.fixture
def session():
    if TEST_DATABASE_URL:
        # PostgreSQL (or another database server): all the tests share it,
        # so we drop and create the tables again before every test.
        engine = create_engine(TEST_DATABASE_URL)
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    else:
        # StaticPool: all the connections share the same database in memory.
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )

        @event.listens_for(engine, "connect")
        def turn_on_foreign_keys(connection, connection_record):
            connection.execute("PRAGMA foreign_keys = ON")

        Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()
