"""Application configuration management using Pydantic Settings."""

from typing import List, Union
from urllib.parse import quote, urlsplit, unquote
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    # Application
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # Server
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Provenance and Simulation
    DATA_SOURCE_MODE: str = "SIMULATION"
    SIMULATION_DEFAULT_SEED: int = 42
    ENABLE_SIMULATION_RESET: bool = True

    # JWT Authentication & RBAC Security (DEC-08)
    JWT_SECRET_KEY: str = (
        "ph-dbms-local-dev-jwt-secret-key-change-in-production-0123456789"
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = (
        480  # 8 hours (full shift / extended session)
    )
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = 5
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 300
    DEFAULT_ADMIN_PASSWORD: str = "Admin@1234"
    DEFAULT_OPERATOR_PASSWORD: str = "Operator@1234"

    # MySQL Database
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_DATABASE: str = "post_harvest_db"
    MYSQL_USER: str = "post_harvest_app"
    MYSQL_PASSWORD: str = "apppassword_local"
    MYSQL_ROOT_PASSWORD: str = "rootpassword_local"
    DATABASE_URL: str = ""

    # MongoDB Telemetry Database
    MONGODB_HOST: str = "localhost"
    MONGODB_PORT: int = 27017
    MONGODB_DATABASE: str = "post_harvest_telemetry"
    MONGODB_USER: str = "admin"
    MONGODB_PASSWORD: str = "adminpassword_local"
    MONGODB_URI: str = ""

    # Cloud LLM Analytics Summary (Google Gemini API — server-side only)
    GEMINI_CLOUD_APPROVED: bool = False
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_TIMEOUT_SECONDS: float = 30.0

    @model_validator(mode="after")
    def configure_connections(self):
        # Resolve individual environment settings before building fallback URLs.
        if not self.DATABASE_URL:
            self.DATABASE_URL = (
                f"mysql+pymysql://{quote(self.MYSQL_USER, safe='')}:"
                f"{quote(self.MYSQL_PASSWORD, safe='')}@"
                f"{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
            )
        if not self.MONGODB_URI:
            self.MONGODB_URI = (
                f"mongodb://{quote(self.MONGODB_USER, safe='')}:"
                f"{quote(self.MONGODB_PASSWORD, safe='')}@"
                f"{self.MONGODB_HOST}:{self.MONGODB_PORT}/"
                f"{self.MONGODB_DATABASE}?authSource=admin"
            )
        if self.ENVIRONMENT.strip().lower() not in {"development", "testing", "test"}:
            fields = type(self).model_fields
            defaults = {
                fields[name].default
                for name in (
                    "JWT_SECRET_KEY",
                    "DEFAULT_ADMIN_PASSWORD",
                    "DEFAULT_OPERATOR_PASSWORD",
                    "MYSQL_PASSWORD",
                    "MONGODB_PASSWORD",
                )
            }
            secrets = (
                self.JWT_SECRET_KEY,
                self.DEFAULT_ADMIN_PASSWORD,
                self.DEFAULT_OPERATOR_PASSWORD,
                unquote(urlsplit(self.DATABASE_URL).password or ""),
                unquote(urlsplit(self.MONGODB_URI).password or ""),
            )
            if len(self.JWT_SECRET_KEY.strip()) < 32 or any(
                not value.strip()
                or value in defaults
                or value.startswith("change_this")
                for value in secrets
            ):
                raise ValueError(
                    "Configure a private JWT key (32+ characters), user passwords "
                    "and database credentials outside development and testing."
                )
        return self

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json

                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v


settings = Settings()
