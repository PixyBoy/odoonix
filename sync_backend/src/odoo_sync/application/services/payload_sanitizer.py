from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

SENSITIVE_KEYS = {
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "api_key",
    "email",
    "phone",
    "mobile",
}


class PayloadSanitizer:
    def __init__(
        self,
        *,
        message_max_length: int = 500,
        summary_max_length: int = 1000,
        payload_max_depth: int = 3,
        string_max_length: int = 160,
    ) -> None:
        self.message_max_length = message_max_length
        self.summary_max_length = summary_max_length
        self.payload_max_depth = payload_max_depth
        self.string_max_length = string_max_length

    def message(self, value: object) -> str:
        return self._clean_string(str(value), self.message_max_length)

    def summary(self, value: object) -> str:
        return self._clean_string(str(value), self.summary_max_length)

    def error_payload(
        self,
        *,
        entity_type: str,
        odoo_id: int | None,
        operation: str,
        error_type: str,
        context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "entity_type": entity_type,
            "odoo_id": odoo_id,
            "operation": operation,
            "error_type": error_type,
        }
        if context:
            payload["context"] = self.sanitize(context)
        json.dumps(payload)
        return payload

    def sanitize(self, value: Any, *, _depth: int = 0) -> Any:
        if _depth >= self.payload_max_depth:
            return "[truncated]"
        if isinstance(value, Mapping):
            result: dict[str, Any] = {}
            for key, item in value.items():
                key_text = str(key)
                if self._is_sensitive_key(key_text):
                    continue
                result[key_text[: self.string_max_length]] = self.sanitize(item, _depth=_depth + 1)
            return result
        if isinstance(value, str):
            return self._clean_string(value, self.string_max_length)
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            return [self.sanitize(item, _depth=_depth + 1) for item in list(value)[:20]]
        if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
            return value
        return self._clean_string(type(value).__name__, self.string_max_length)

    def _is_sensitive_key(self, key: str) -> bool:
        lowered = key.lower()
        return any(sensitive in lowered for sensitive in SENSITIVE_KEYS)

    def _clean_string(self, value: str, limit: int) -> str:
        cleaned = re.sub(r"[\w.+-]+@[\w.-]+", "[redacted]", value)
        cleaned = re.sub(r"\+?\d[\d\s().-]{6,}\d", "[redacted]", cleaned)
        for word in SENSITIVE_KEYS:
            cleaned = re.sub(word, "[redacted]", cleaned, flags=re.IGNORECASE)
        if len(cleaned) > limit:
            return cleaned[: limit - 3] + "..."
        return cleaned
