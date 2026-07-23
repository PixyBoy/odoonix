from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from sqlalchemy.exc import IntegrityError


class PersistenceError(RuntimeError):
    def __init__(self, message: str, *, context: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.context = MappingProxyType(dict(context or {}))


class PersistenceConfigurationError(PersistenceError):
    pass


class EntityNotFoundError(PersistenceError):
    pass


class MissingDependencyError(PersistenceError):
    pass


class DuplicateEntityError(PersistenceError):
    pass


class PersistenceIntegrityError(PersistenceError):
    pass


class PersistenceSerializationError(PersistenceError):
    pass


class TransactionStateError(PersistenceError):
    pass


class PersistenceUnexpectedError(PersistenceError):
    pass


def translate_integrity_error(
    exc: IntegrityError,
    *,
    entity_type: str,
    odoo_id: int | None = None,
) -> PersistenceError:
    text = str(getattr(exc.orig, "diag", "")) + " " + str(exc.orig)
    context: dict[str, Any] = {"entity_type": entity_type}
    if odoo_id is not None:
        context["odoo_id"] = odoo_id
    if "uq_" in text or "duplicate key value violates unique constraint" in text:
        return DuplicateEntityError("duplicate Odoo entity", context=context)
    if "foreign key constraint" in text:
        return MissingDependencyError("missing related entity", context=context)
    return PersistenceIntegrityError("database integrity error", context=context)
