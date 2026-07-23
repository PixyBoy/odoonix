from __future__ import annotations

from functools import lru_cache
from typing import Any
from urllib.parse import urlparse, urlunparse

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    sync_db_host: str = Field(default="sync-db", alias="SYNC_DB_HOST")
    sync_db_port: int = Field(default=5432, alias="SYNC_DB_PORT", ge=1, le=65535)
    sync_db_name: str = Field(default="odoonix_sync", alias="SYNC_DB_NAME")
    sync_db_user: str = Field(default="sync", alias="SYNC_DB_USER")
    sync_db_password: SecretStr = Field(default=SecretStr("sync"), alias="SYNC_DB_PASSWORD")
    sync_db_echo: bool = Field(default=False, alias="SYNC_DB_ECHO")
    sync_db_pool_size: int = Field(default=5, alias="SYNC_DB_POOL_SIZE", ge=1)
    sync_db_max_overflow: int = Field(default=10, alias="SYNC_DB_MAX_OVERFLOW", ge=0)
    sync_db_pool_timeout_seconds: int = Field(
        default=30,
        alias="SYNC_DB_POOL_TIMEOUT_SECONDS",
        ge=1,
    )
    sync_db_pool_recycle_seconds: int = Field(
        default=1800,
        alias="SYNC_DB_POOL_RECYCLE_SECONDS",
        ge=1,
    )
    odoo_url: str = Field(default="http://localhost:8069", alias="ODOO_URL")
    odoo_database: str = Field(default="odoo", alias="ODOO_DATABASE")
    odoo_username: str = Field(default="admin", alias="ODOO_USERNAME")
    odoo_password: SecretStr = Field(default=SecretStr("admin"), alias="ODOO_PASSWORD")
    odoo_request_timeout_seconds: float = Field(
        default=10.0,
        alias="ODOO_REQUEST_TIMEOUT_SECONDS",
        gt=0,
    )
    odoo_page_size: int = Field(default=200, alias="ODOO_PAGE_SIZE", ge=1, le=1000)
    odoo_max_page_size: int = Field(default=1000, alias="ODOO_MAX_PAGE_SIZE", ge=1, le=1000)
    odoo_retry_attempts: int = Field(default=3, alias="ODOO_RETRY_ATTEMPTS", ge=1)
    odoo_retry_base_delay_seconds: float = Field(
        default=0.2,
        alias="ODOO_RETRY_BASE_DELAY_SECONDS",
        gt=0,
    )
    odoo_retry_max_delay_seconds: float = Field(
        default=2.0,
        alias="ODOO_RETRY_MAX_DELAY_SECONDS",
        gt=0,
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")
    sync_error_message_max_length: int = Field(
        default=500,
        alias="SYNC_ERROR_MESSAGE_MAX_LENGTH",
        ge=50,
        le=5000,
    )
    sync_error_summary_max_length: int = Field(
        default=1000,
        alias="SYNC_ERROR_SUMMARY_MAX_LENGTH",
        ge=50,
        le=10000,
    )
    sync_log_payload_max_depth: int = Field(
        default=3,
        alias="SYNC_LOG_PAYLOAD_MAX_DEPTH",
        ge=1,
        le=10,
    )
    sync_lock_key: int = Field(
        default=6_809_341_721_997_645_011,
        alias="SYNC_LOCK_KEY",
        ge=-(2**63),
        le=2**63 - 1,
    )
    sync_stale_run_after_seconds: int = Field(
        default=900,
        alias="SYNC_STALE_RUN_AFTER_SECONDS",
        ge=60,
    )

    @field_validator(
        "sync_db_host",
        "sync_db_name",
        "sync_db_user",
        "odoo_database",
        "odoo_username",
    )
    @classmethod
    def reject_empty_string(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value must not be empty")
        return stripped

    @field_validator("sync_db_password")
    @classmethod
    def reject_empty_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("value must not be empty")
        return value

    @field_validator("odoo_password")
    @classmethod
    def reject_empty_odoo_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("value must not be empty")
        return value

    @field_validator("sync_db_host")
    @classmethod
    def reject_odoo_database_host(cls, value: str) -> str:
        if value.strip().lower() == "odoo-db":
            raise ValueError("sync backend must not connect to odoo-db")
        return value

    @field_validator("odoo_url")
    @classmethod
    def normalize_odoo_url(cls, value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("ODOO_URL must be an absolute http or https URL")
        if parsed.username or parsed.password:
            raise ValueError("ODOO_URL must not contain credentials")
        if parsed.query or parsed.fragment:
            raise ValueError("ODOO_URL must not contain query strings or fragments")
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "", ""))

    @model_validator(mode="after")
    def validate_odoo_page_and_retry_settings(self) -> Settings:
        if self.odoo_page_size > self.odoo_max_page_size:
            raise ValueError("ODOO_PAGE_SIZE must not exceed ODOO_MAX_PAGE_SIZE")
        if self.odoo_retry_base_delay_seconds > self.odoo_retry_max_delay_seconds:
            raise ValueError("ODOO_RETRY_BASE_DELAY_SECONDS must not exceed max delay")
        if self.log_format not in {"json", "console"}:
            raise ValueError("LOG_FORMAT must be json or console")
        if self.log_level.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL is invalid")
        return self

    def sqlalchemy_url(self, database: str | None = None) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.sync_db_user,
            password=self.sync_db_password.get_secret_value(),
            host=self.sync_db_host,
            port=self.sync_db_port,
            database=database or self.sync_db_name,
        )

    def sanitized(self) -> dict[str, Any]:
        return {
            "sync_db_host": self.sync_db_host,
            "sync_db_port": self.sync_db_port,
            "sync_db_name": self.sync_db_name,
            "sync_db_user": self.sync_db_user,
            "sync_db_password": "***",
            "sync_db_echo": self.sync_db_echo,
            "sync_db_pool_size": self.sync_db_pool_size,
            "sync_db_max_overflow": self.sync_db_max_overflow,
            "sync_db_pool_timeout_seconds": self.sync_db_pool_timeout_seconds,
            "sync_db_pool_recycle_seconds": self.sync_db_pool_recycle_seconds,
            "odoo_url": self.odoo_url,
            "odoo_database": self.odoo_database,
            "odoo_username": self.odoo_username,
            "odoo_password": "***",
            "odoo_request_timeout_seconds": self.odoo_request_timeout_seconds,
            "odoo_page_size": self.odoo_page_size,
            "odoo_max_page_size": self.odoo_max_page_size,
            "odoo_retry_attempts": self.odoo_retry_attempts,
            "odoo_retry_base_delay_seconds": self.odoo_retry_base_delay_seconds,
            "odoo_retry_max_delay_seconds": self.odoo_retry_max_delay_seconds,
            "log_level": self.log_level,
            "log_format": self.log_format,
            "sync_error_message_max_length": self.sync_error_message_max_length,
            "sync_error_summary_max_length": self.sync_error_summary_max_length,
            "sync_log_payload_max_depth": self.sync_log_payload_max_depth,
            "sync_lock_key": self.sync_lock_key,
            "sync_stale_run_after_seconds": self.sync_stale_run_after_seconds,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
