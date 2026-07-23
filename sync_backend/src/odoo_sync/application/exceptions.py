from __future__ import annotations


class SyncError(RuntimeError):
    pass


class SyncFatalError(SyncError):
    pass


class MissingIncrementalBaselineError(SyncFatalError):
    pass


class SyncLogPersistenceError(SyncFatalError):
    pass


class CounterReconciliationError(SyncFatalError):
    pass
