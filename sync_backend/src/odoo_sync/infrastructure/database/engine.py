from __future__ import annotations

from sqlalchemy import Engine
from sqlalchemy import create_engine as sqlalchemy_create_engine

from odoo_sync.config import Settings


def create_engine(settings: Settings) -> Engine:
    return sqlalchemy_create_engine(
        settings.sqlalchemy_url(),
        echo=settings.sync_db_echo,
        pool_pre_ping=True,
        pool_size=settings.sync_db_pool_size,
        max_overflow=settings.sync_db_max_overflow,
        pool_timeout=settings.sync_db_pool_timeout_seconds,
        pool_recycle=settings.sync_db_pool_recycle_seconds,
    )
