from __future__ import annotations

import importlib

import pytest
from pydantic import SecretStr, ValidationError

from odoo_sync.config import Settings

pytestmark = pytest.mark.unit


def test_valid_configuration() -> None:
    settings = Settings(
        SYNC_DB_HOST="sync-db",
        SYNC_DB_PORT=5432,
        SYNC_DB_NAME="odoonix_sync",
        SYNC_DB_USER="sync",
        SYNC_DB_PASSWORD=SecretStr("sync"),
    )

    assert settings.sync_db_host == "sync-db"
    assert settings.sqlalchemy_url().drivername == "postgresql+psycopg"


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("sync_db_name", ""),
        ("sync_db_user", ""),
        ("sync_db_password", ""),
    ],
)
def test_required_strings_reject_empty_values(field_name: str, value: str) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({field_name: value})


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("sync_db_port", 0),
        ("sync_db_pool_size", 0),
        ("sync_db_max_overflow", -1),
        ("sync_db_pool_timeout_seconds", 0),
        ("sync_db_pool_recycle_seconds", 0),
    ],
)
def test_invalid_numeric_values(field_name: str, value: int) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({field_name: value})


def test_safe_url_construction_encodes_reserved_password_characters() -> None:
    settings = Settings(SYNC_DB_PASSWORD=SecretStr("pa:ss/word@"))

    rendered = settings.sqlalchemy_url().render_as_string(hide_password=False)

    assert "pa%3Ass%2Fword%40" in rendered
    assert "pa:ss/word@" not in rendered


def test_sanitized_representation_hides_password() -> None:
    settings = Settings(SYNC_DB_PASSWORD=SecretStr("secret"))

    sanitized = settings.sanitized()

    assert sanitized["sync_db_password"] == "***"
    assert "secret" not in str(sanitized)


def test_reject_odoo_db_host() -> None:
    with pytest.raises(ValidationError):
        Settings(SYNC_DB_HOST="odoo-db")


def test_settings_are_not_instantiated_at_import_time() -> None:
    module = importlib.import_module("odoo_sync.config")

    assert "Settings()" not in module.__dict__.values()
