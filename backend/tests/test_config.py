"""Configuration checks with synthetic, process-local settings."""

from urllib.parse import urlsplit, unquote

import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def test_urls_use_environment_and_escape_credentials(monkeypatch):
    for name in ("MYSQL", "MONGODB"):
        monkeypatch.setenv(name + "_HOST", "db.internal")
        monkeypatch.setenv(name + "_PASSWORD", "test:/?#@+%")
    config = Settings(
        _env_file=None, ENVIRONMENT="testing", DATABASE_URL="", MONGODB_URI=""
    )
    for uri in (config.DATABASE_URL, config.MONGODB_URI):
        parsed = urlsplit(uri)
        assert parsed.hostname == "db.internal"
        assert unquote(parsed.password) == "test:/?#@+%"


def test_production_rejects_demo_settings():
    with pytest.raises(ValidationError, match="private JWT key"):
        Settings(_env_file=None, ENVIRONMENT="production", JWT_SECRET_KEY="short")


def test_explicit_urls_take_precedence():
    sql = "mysql+pymysql://user:synthetic@mysql/example"
    mongo = "mongodb://user:synthetic@mongo/example"
    config = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL=sql,
        MONGODB_URI=mongo,
        JWT_SECRET_KEY="x" * 32,
        DEFAULT_ADMIN_PASSWORD="synthetic-1",
        DEFAULT_OPERATOR_PASSWORD="synthetic-2",
    )
    assert config.DATABASE_URL == sql
    assert config.MONGODB_URI == mongo
