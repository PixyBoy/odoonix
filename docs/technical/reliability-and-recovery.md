# Sync Reliability and Recovery

The backend sync uses an application-level `SyncExecutionLock` port. Production wires this
to `PostgresSyncExecutionLock`, which owns a dedicated SQLAlchemy connection for the whole
sync lifecycle and uses PostgreSQL session advisory locks.

## Execution Lock

The lock is acquired before stale-run reconciliation and before any new `sync_runs` row is
created. Acquisition is non-blocking. If another process owns the lock, the service raises
`SyncAlreadyRunningError`, logs `sync_lock_contention` with reason code
`sync_already_running`, and the CLI exits with code `75`.

The default lock key is `6809341721997645011` and can be overridden through
`SYNC_LOCK_KEY`. The value is validated as a signed PostgreSQL `bigint`.

The PostgreSQL adapter explicitly unlocks on exit and always closes the lock connection in
a `finally` block. If a process dies before explicit unlock, PostgreSQL releases the
session advisory lock when the connection closes.

## Stale Running Runs

Interrupted processes can leave a run in `running` state. After the new process owns the
execution lock, the sync engine fails stale `running` rows whose `started_at` is older than
`SYNC_STALE_RUN_AFTER_SECONDS`. The default is `900`; the minimum accepted value is `60`.

Reconciliation updates only the stale `running` rows:

- `status` becomes `failed`
- `finished_at` is set to the injected UTC clock value
- `error_summary` receives a bounded operational reason
- existing counters are preserved

When rows are reconciled, the service logs `stale_sync_runs_reconciled` with the count,
cutoff timestamp, and reason code `stale_running_sync_run`.

## Cancellation

Signal handling stays outside the application service. The handler only sets the injected
shutdown flag. The sync engine checks that flag before each entity, before each page fetch,
and before each record. A current record transaction may finish, but no new record starts
after cancellation is observed. The active run is finalized as `cancelled`, and the CLI
returns `130`.

## Per-Record Isolation

Each record is persisted in its own Unit of Work transaction. A failed record rolls back
only its own transaction, records a sanitized `sync_logs` entry, increments the failed
counter, and does not stop independent records.

## Safe Retry Procedure

If a sync exits with code `75`, another sync is already active. Wait for that run to finish
or inspect `python -m odoo_sync status`. If the process was interrupted, retry normally;
the next lock owner reconciles stale `running` rows before creating a new run.

Replacing PostgreSQL only requires another implementation of `SyncExecutionLock`; the
application service does not import SQLAlchemy or PostgreSQL lock functions.
