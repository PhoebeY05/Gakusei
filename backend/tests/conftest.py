"""Shared pytest fixtures: an isolated SQLite DB and a TestClient."""

from __future__ import annotations

import os
from collections.abc import Iterator

# Keep the suite hermetic: the FX service never touches the network in tests.
os.environ.setdefault("BUDGET_FX_ALLOW_NETWORK", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import create_app
from app.models import Account, Category, Transaction  # noqa: F401 (register tables)
from app.profiles.service import active_profile_id
from app.seed import seed_all


@pytest.fixture
def db_session() -> Iterator[Session]:
    # A single shared in-memory database for the test, seeded once.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _record):  # noqa: ANN001
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestSession()
    seed_all(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def profile(db_session: Session) -> int:
    """The id of the seeded, active trip profile for this test DB."""
    return active_profile_id(db_session)


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    app = create_app()
    # Use the seeded in-memory session directly. Not entering the TestClient
    # context manager keeps the app's lifespan (real migrations + seeding) from
    # running, which we do not want in tests.
    app.dependency_overrides[get_session] = lambda: db_session
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
