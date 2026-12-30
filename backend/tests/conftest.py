"""Shared database isolation for API tests."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import main
from backend.app.core.security import login_rate_limiter
from backend.app.database.base import Base
from backend.app.database.mysql import get_db
from backend.app.services.auth_service import ensure_auth_tables_and_seed_users


@pytest.fixture
def api_db(monkeypatch):
    """Use one in-memory SQLite database for startup and requests per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    sessions = sessionmaker(bind=engine, autoflush=False)

    def seed_users():
        with sessions() as db:
            return ensure_auth_tables_and_seed_users(db_session=db)

    def override_get_db():
        with sessions() as db:
            yield db

    login_rate_limiter.reset_all()
    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setattr(main, "ensure_auth_tables_and_seed_users", seed_users)
        monkeypatch.setattr(main, "SessionLocal", sessions)
        monkeypatch.setitem(main.app.dependency_overrides, get_db, override_get_db)
        yield sessions
    finally:
        engine.dispose()
        login_rate_limiter.reset_all()
