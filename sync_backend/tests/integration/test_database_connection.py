from __future__ import annotations

import pytest
from sqlalchemy import Engine, text

from odoo_sync.config import Settings
from odoo_sync.infrastructure.database.engine import create_engine
from odoo_sync.infrastructure.database.session import create_session_factory, session_scope

pytestmark = pytest.mark.integration


def test_engine_connects_to_postgresql_15(settings: Settings) -> None:
    engine = create_engine(settings)
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
            version = connection.execute(text("SHOW server_version_num")).scalar_one()
            assert int(version) >= 150000
        assert engine.pool._pre_ping is True
    finally:
        engine.dispose()


def test_session_closes_and_exception_rolls_back(migrated_engine: Engine) -> None:
    factory = create_session_factory(migrated_engine)

    with pytest.raises(RuntimeError), session_scope(factory) as session:
        session.execute(text("CREATE TEMP TABLE rollback_probe (id integer)"))
        raise RuntimeError("force rollback")

    with migrated_engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1
