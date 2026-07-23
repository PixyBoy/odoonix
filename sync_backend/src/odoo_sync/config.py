from __future__ import annotations

from functools import lru_cache
from typing import Any

from pydantic import Field, SecretStr, field_validator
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

    @field_validator("sync_db_host", "sync_db_name", "sync_db_user")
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

    @field_validator("sync_db_host")
    @classmethod
    def reject_odoo_database_host(cls, value: str) -> str:
        if value.strip().lower() == "odoo-db":
            raise ValueError("sync backend must not connect to odoo-db")
        return value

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
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
