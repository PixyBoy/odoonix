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
    settings = Settings(
        SYNC_DB_PASSWORD=SecretStr("secret"), ODOO_PASSWORD=SecretStr("odoo-secret")
    )

    sanitized = settings.sanitized()

    assert sanitized["sync_db_password"] == "***"
    assert sanitized["odoo_password"] == "***"
    assert "secret" not in str(sanitized)
    assert "odoo-secret" not in str(sanitized)


def test_reject_odoo_db_host() -> None:
    with pytest.raises(ValidationError):
        Settings(SYNC_DB_HOST="odoo-db")


@pytest.mark.parametrize(
    "url",
    [
        "ftp://odoo:8069",
        "http://user:pass@odoo:8069",
        "http://odoo:8069?debug=1",
        "http://odoo:8069#fragment",
    ],
)
def test_reject_invalid_odoo_urls(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(ODOO_URL=url)


def test_normalize_odoo_url_trailing_slash() -> None:
    assert Settings(ODOO_URL="https://odoo.example.test/").odoo_url == "https://odoo.example.test"


def test_default_odoo_page_size_must_not_exceed_maximum() -> None:
    with pytest.raises(ValidationError):
        Settings(ODOO_PAGE_SIZE=11, ODOO_MAX_PAGE_SIZE=10)


def test_reliability_defaults_are_sanitized() -> None:
    settings = Settings()

    assert settings.odoo_page_size == 200
    assert settings.odoo_max_page_size == 1000
    assert settings.sync_stale_run_after_seconds == 900
    assert settings.sanitized()["sync_lock_key"] == settings.sync_lock_key
    assert settings.sanitized()["sync_stale_run_after_seconds"] == 900


def test_lock_key_must_fit_postgres_bigint() -> None:
    with pytest.raises(ValidationError):
        Settings(SYNC_LOCK_KEY=2**63)


def test_settings_are_not_instantiated_at_import_time() -> None:
    module = importlib.import_module("odoo_sync.config")

    assert "Settings()" not in module.__dict__.values()
