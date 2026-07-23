from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

import pytest

from odoo_sync.config import Settings
from odoo_sync.infrastructure.logging import configure_logging

pytestmark = pytest.mark.unit


def test_configure_logging_emits_json_without_duplicate_handlers(
    capsys: pytest.CaptureFixture[str],
) -> None:
    logger = configure_logging(Settings(LOG_FORMAT="json", LOG_LEVEL="INFO"))
    handler_count = len(logging.getLogger().handlers)
    watermark_to = datetime(2026, 7, 23, 19, 15, 46, tzinfo=UTC)
    logger.info(
        "sync_started",
        sync_run_id=1,
        password="secret",
        watermark_to=watermark_to,
        nested={"finished_at": watermark_to},
    )

    logger = configure_logging(Settings(LOG_FORMAT="json", LOG_LEVEL="INFO"))
    assert len(logging.getLogger().handlers) == handler_count
    logger.info("sync_completed", sync_run_id=1)

    lines = [line for line in capsys.readouterr().err.splitlines() if line]
    parsed = [json.loads(line) for line in lines]
    assert parsed[0]["event"] == "sync_started"
    assert parsed[0]["level"] == "info"
    assert "timestamp" in parsed[0]
    assert parsed[0]["password"] == "***"
    assert parsed[0]["watermark_to"] == "2026-07-23T19:15:46+00:00"
    assert parsed[0]["nested"]["finished_at"] == "2026-07-23T19:15:46+00:00"
    assert "secret" not in lines[0]
