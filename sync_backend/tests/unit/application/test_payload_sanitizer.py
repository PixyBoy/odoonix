from __future__ import annotations

import copy
import json

import pytest

from odoo_sync.application.services.payload_sanitizer import PayloadSanitizer

pytestmark = pytest.mark.unit


def test_payload_sanitizer_redacts_sensitive_nested_values_without_mutation() -> None:
    sanitizer = PayloadSanitizer(payload_max_depth=3, string_max_length=20)
    original = {
        "Password": "secret",
        "nested": {
            "api_key": "token",
            "safe": "abcdef" * 10,
            "items": [{"email": "a@example.test", "id": 1}],
        },
        "phone": "+98-912-1234567",
    }
    before = copy.deepcopy(original)

    sanitized = sanitizer.sanitize(original)

    assert original == before
    assert "Password" not in sanitized
    assert "api_key" not in str(sanitized)
    assert "example.test" not in str(sanitized)
    json.dumps(sanitized)


def test_message_limits_and_redacts() -> None:
    sanitizer = PayloadSanitizer(message_max_length=12)

    message = sanitizer.message("password abcdefghijklmnop")

    assert len(message) <= 12
    assert "password" not in message.lower()
