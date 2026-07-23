from __future__ import annotations


class ContractValidationError(ValueError):
    """Raised when immutable internal data violates domain invariants."""
