# Persistence Boundary

The persistence layer maps internal contracts into the Sync PostgreSQL schema. It does
not call Odoo and does not run synchronization workflows.

```mermaid
flowchart TD
    service["Future Sync Service"] --> uow_port["UnitOfWork Port"]
    uow_port --> repo_ports["Repository Ports"]
    uow_port --> sql_uow["SQLAlchemy Unit of Work"]
    sql_uow --> sql_repos["SQLAlchemy Repositories"]
    sql_repos --> db["Sync PostgreSQL"]
```

## Responsibilities

Repository ports define the application-facing persistence API for contacts, products,
sale orders, sale order lines, sync runs, and sync logs. They do not expose sessions,
SQL expressions, query objects, result objects, URLs, or transaction methods.

SQLAlchemy repositories implement entity-specific persistence. They query by unique Odoo
ID, insert missing rows, compare synchronized fields, update only changed rows, and
return `PersistenceResult` with `inserted`, `updated`, or `unchanged`.

The Unit of Work owns transaction boundaries. It creates one Session per UoW instance,
shares that Session across all repositories, requires explicit `commit()`, rolls back
when no commit occurs, rolls back on escaping exceptions, and always closes the Session.

Repositories do not commit because a future sync service must be able to group multiple
repository writes atomically or isolate each record in its own UoW.

## Upsert Semantics

Insert creates a missing row and flushes so the internal primary key is available.

Update assigns only changed synchronized fields and flushes. Equal values are not
assigned.

Unchanged returns the existing entity without flushing, emits no SQL `UPDATE`, and
leaves `updated_at` unchanged.

Every Odoo entity table keeps a unique `odoo_id`. The database remains the final
authority for duplicate, foreign-key, and check-constraint protection.

## Relationships

Sale orders resolve `customer_odoo_id` to `contacts.id` before persistence. Sale order
lines resolve `sale_order_odoo_id` to `sale_orders.id` and `product_odoo_id` to
`products.id`.

Internal foreign-key columns store internal primary keys only. Missing related records
raise `MissingDependencyError` with safe entity metadata.

## Failure Recovery

One failed Unit of Work can roll back without invalidating later UoW instances. This
supports the future per-record pattern where records 1 and 2 commit, record 3 rolls
back, and records 4 and 5 still commit.

## Exceptions

Persistence exceptions are rooted at `PersistenceError`:

- `PersistenceConfigurationError`
- `EntityNotFoundError`
- `MissingDependencyError`
- `DuplicateEntityError`
- `PersistenceIntegrityError`
- `PersistenceSerializationError`
- `TransactionStateError`
- `PersistenceUnexpectedError`

SQLAlchemy integrity failures are translated at repository flush boundaries. Exception
context contains safe metadata only, not database URLs or credentials.

## Sync Runs

`SyncRunRepository` persists lifecycle state only:

- `pending`
- `running`
- `completed`
- `completed_with_errors`
- `failed`
- `cancelled`

It stores caller-supplied counters, watermarks, finish time, and optional error summary.
It does not calculate counters, choose final status, retry runs, or persist cursors
automatically.

## Sync Logs

`SyncLogRepository` stores application-prepared per-record log details for `fetch`,
`map`, `insert`, `update`, and `skip` operations with `success`, `error`, or `skipped`
status. Payload snapshots must already be safe and JSON serializable.

## Current Exclusions

This layer does not implement full sync, incremental sync, scheduling, workers, HTTP
endpoints, cursor persistence policy, logging policy, payload sanitization, or Odoo
reads.
