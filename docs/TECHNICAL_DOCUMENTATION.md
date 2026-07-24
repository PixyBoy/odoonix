# Technical Documentation

## Purpose and Scope

This document explains the implemented Odoo-to-PostgreSQL synchronization backend. The
system is scoped to reading Odoo 17 Contacts, Products, Sale Orders, and Sale Order
Lines, mapping them into internal contracts, and persisting them into a separate
PostgreSQL database.

Out of scope: reverse synchronization, delete propagation, public HTTP API, scheduler,
task queue, dashboard, metrics stack, and production deployment orchestration.

## System Context

```mermaid
flowchart LR
    Operator["Operator"] -->|"docker compose / CLI"| Backend["Sync Backend"]
    Backend -->|"XML-RPC read"| Odoo["Odoo 17"]
    Odoo -->|"business data"| Backend
    Backend -->|"upsert and logs"| SyncDB["Sync PostgreSQL"]
```

## Runtime Architecture

Compose runs two PostgreSQL databases: `odoo-db` for Odoo and `sync-db` for synchronized
data. `odoo-init` initializes Odoo, `odoo` serves web and XML-RPC traffic, `odoo-seed`
creates deterministic assessment data, `sync-migrate` applies Alembic migrations, and
`sync` performs a full synchronization by default. `sync-backend-test` is available
under the `test` profile.

Long-running services are `odoo-db`, `odoo`, and `sync-db`. Initialization, seed,
migration, sync, and tests are one-shot processes.

## Source-Code Structure

```text
sync_backend/
  migrations/                     Alembic environment and revisions
  src/odoo_sync/
    domain/                       immutable contracts and validation
    application/                  ports and orchestration services
    infrastructure/database/      SQLAlchemy models, repositories, UoW, lock
    infrastructure/odoo/          XML-RPC client, adapter, mappers
    infrastructure/logging/       structlog configuration
    presentation/cli/             output and exit-code contract
    bootstrap.py                  composition root
    cli.py                        command-line interface
  tests/                          unit, integration, Odoo, sync, and E2E tests
```

## Dependency Direction

```text
Domain <- Application <- Infrastructure <- Composition Root
```

```mermaid
flowchart LR
    Domain["Domain contracts"] --> Application["Application services and ports"]
    Application --> Infrastructure["Infrastructure adapters"]
    Infrastructure --> Bootstrap["Composition root"]
```

Application code depends on ports so tests can use fake readers, locks, clocks, and Unit
of Work factories. Infrastructure implements those ports. Repositories are separate from
services so transaction behavior is owned by the Unit of Work. Environment loading
happens in settings and composition, not inside domain or orchestration logic.

## Domain and Internal Contracts

Key contracts are in
[`sync_backend/src/odoo_sync/domain/contracts`](../sync_backend/src/odoo_sync/domain/contracts).

| Contract            | Fields                                                                                                                                                  |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | ------------------ | ----------------------------------------------- | ----- |
| `ContactData`       | `odoo_id:int`, `name:str`, `email:str                                                                                                                   | None`, `phone:str                                                                         | None`, `mobile:str | None`, `active:bool`, `odoo_write_date:datetime | None` |
| `ProductData`       | `odoo_id:int`, `name:str`, `internal_reference:str                                                                                                      | None`, `sale_price:Decimal`, `product_type:str`, `active:bool`, `odoo_write_date:datetime | None`              |
| `SaleOrderData`     | `odoo_id:int`, `order_number:str`, `customer_odoo_id:int`, `order_date:datetime`, `state:str`, `total_amount:Decimal`, `odoo_write_date:datetime        | None`                                                                                     |
| `SaleOrderLineData` | `odoo_id:int`, `sale_order_odoo_id:int`, `product_odoo_id:int`, `quantity:Decimal`, `unit_price:Decimal`, `subtotal:Decimal`, `odoo_write_date:datetime | None`                                                                                     |

Read pages and outcomes are defined in
[`read_outcome.py`](../sync_backend/src/odoo_sync/domain/read_outcome.py). Persistence
outcomes and counters are defined in
[`persistence.py`](../sync_backend/src/odoo_sync/domain/persistence.py). Sync requests
and results are defined in [`sync.py`](../sync_backend/src/odoo_sync/domain/sync.py).

## Odoo Integration

The Odoo adapter uses XML-RPC `execute_kw` against `search_read`. It authenticates
through `/xmlrpc/2/common` and reads through `/xmlrpc/2/object`.

| Entity          | Odoo model        | Fields                                                                                          |
| --------------- | ----------------- | ----------------------------------------------------------------------------------------------- |
| Contact         | `res.partner`     | `id`, `name`, `email`, `phone`, `mobile`, `active`, `write_date`                                |
| Product         | `product.product` | `id`, `name`, `default_code`, `list_price`, `detailed_type`, `active`, `write_date`             |
| Sale Order      | `sale.order`      | `id`, `name`, `partner_id`, `date_order`, `state`, `amount_total`, `write_date`                 |
| Sale Order Line | `sale.order.line` | `id`, `order_id`, `product_id`, `product_uom_qty`, `price_unit`, `price_subtotal`, `write_date` |

The domain uses `id > after_id`, `write_date > updated_after`, and
`write_date <= updated_until`, ordered by `id asc`. Odoo false values become `None` for
optional strings and datetimes. Many2one values are normalized from Odoo lists to source
IDs. Numeric values use `Decimal`. Datetimes are normalized to timezone-aware UTC.

## Mapping Rules

### Contacts

| Odoo field   | Internal field    | Database column   | Type         | Nullable | Rule                |
| ------------ | ----------------- | ----------------- | ------------ | -------- | ------------------- |
| `id`         | `odoo_id`         | `odoo_id`         | integer      | no       | positive integer    |
| `name`       | `name`            | `name`            | string       | no       | non-empty string    |
| `email`      | `email`           | `email`           | string       | yes      | false/empty to null |
| `phone`      | `phone`           | `phone`           | string       | yes      | false/empty to null |
| `mobile`     | `mobile`          | `mobile`          | string       | yes      | false/empty to null |
| `active`     | `active`          | `active`          | boolean      | no       | must be boolean     |
| `write_date` | `odoo_write_date` | `odoo_write_date` | UTC datetime | yes      | false to null       |

### Products

| Odoo field      | Internal field       | Database column      | Type          | Nullable | Rule                 |
| --------------- | -------------------- | -------------------- | ------------- | -------- | -------------------- |
| `id`            | `odoo_id`            | `odoo_id`            | integer       | no       | positive integer     |
| `name`          | `name`               | `name`               | string        | no       | non-empty string     |
| `default_code`  | `internal_reference` | `internal_reference` | string        | yes      | false/empty to null  |
| `list_price`    | `sale_price`         | `sale_price`         | numeric(16,2) | no       | non-negative Decimal |
| `detailed_type` | `product_type`       | `product_type`       | string        | no       | non-empty string     |
| `active`        | `active`             | `active`             | boolean       | no       | must be boolean      |
| `write_date`    | `odoo_write_date`    | `odoo_write_date`    | UTC datetime  | yes      | false to null        |

### Sale Orders

| Odoo field     | Internal field     | Database column   | Type          | Nullable | Rule                                         |
| -------------- | ------------------ | ----------------- | ------------- | -------- | -------------------------------------------- |
| `id`           | `odoo_id`          | `odoo_id`         | integer       | no       | positive integer                             |
| `name`         | `order_number`     | `order_number`    | string        | no       | non-empty string                             |
| `partner_id`   | `customer_odoo_id` | `customer_id`     | relationship  | no       | many2one source ID resolved to `contacts.id` |
| `date_order`   | `order_date`       | `order_date`      | UTC datetime  | no       | required datetime                            |
| `state`        | `state`            | `state`           | string        | no       | non-empty string                             |
| `amount_total` | `total_amount`     | `total_amount`    | numeric(16,2) | no       | non-negative Decimal                         |
| `write_date`   | `odoo_write_date`  | `odoo_write_date` | UTC datetime  | yes      | false to null                                |

### Sale Order Lines

| Odoo field        | Internal field       | Database column   | Type          | Nullable | Rule                                            |
| ----------------- | -------------------- | ----------------- | ------------- | -------- | ----------------------------------------------- |
| `id`              | `odoo_id`            | `odoo_id`         | integer       | no       | positive integer                                |
| `order_id`        | `sale_order_odoo_id` | `sale_order_id`   | relationship  | no       | many2one source ID resolved to `sale_orders.id` |
| `product_id`      | `product_odoo_id`    | `product_id`      | relationship  | no       | many2one source ID resolved to `products.id`    |
| `product_uom_qty` | `quantity`           | `quantity`        | numeric(16,4) | no       | positive Decimal                                |
| `price_unit`      | `unit_price`         | `unit_price`      | numeric(16,2) | no       | non-negative Decimal                            |
| `price_subtotal`  | `subtotal`           | `subtotal`        | numeric(16,2) | no       | non-negative Decimal                            |
| `write_date`      | `odoo_write_date`    | `odoo_write_date` | UTC datetime  | yes      | false to null                                   |

## Persistence Model

SQLAlchemy models live in
[`sync_backend/src/odoo_sync/infrastructure/database/models`](../sync_backend/src/odoo_sync/infrastructure/database/models).
Alembic revisions create business tables plus `sync_runs` and `sync_logs`.

## Database Schema and Relationships

```mermaid
erDiagram
    contacts ||--o{ sale_orders : customer
    products ||--o{ sale_order_lines : product
    sale_orders ||--o{ sale_order_lines : order
    sync_runs ||--o{ sync_logs : logs
    contacts {
      bigint id PK
      bigint odoo_id UK
      string name
      string email
      string phone
      string mobile
      boolean active
      timestamptz odoo_write_date
    }
    products {
      bigint id PK
      bigint odoo_id UK
      string name
      string internal_reference
      numeric sale_price
      string product_type
      boolean active
    }
    sale_orders {
      bigint id PK
      bigint odoo_id UK
      bigint customer_id FK
      timestamptz order_date
      numeric total_amount
    }
    sale_order_lines {
      bigint id PK
      bigint odoo_id UK
      bigint sale_order_id FK
      bigint product_id FK
      numeric quantity
      numeric unit_price
      numeric subtotal
    }
    sync_runs {
      bigint id PK
      string sync_type
      string status
      timestamptz started_at
      timestamptz finished_at
      integer failed_count
    }
    sync_logs {
      bigint id PK
      bigint sync_run_id FK
      string entity_type
      bigint odoo_id
      string operation
      string status
    }
```

Foreign keys from sale orders to contacts and sale order lines to products use
`RESTRICT`. Sale order lines cascade when a local sale order is deleted. Sync logs
cascade when a sync run is deleted. Numeric precision is `16,2` for money and `16,4` for
quantities. Timestamp columns are timezone-aware.

## Idempotency and Upsert Semantics

Each record follows this decision process:

```text
missing Odoo ID -> insert
existing Odoo ID + changed persisted values -> update
existing Odoo ID + equivalent persisted values -> unchanged
```

The application-side existence check is not the only duplicate protection. Each business
table has a unique Odoo ID constraint, so the database remains the final boundary.

## Full Synchronization

Full sync uses no lower watermark and captures a UTC upper watermark at run start. It
reads records with `write_date <= watermark_to`.

## Incremental Synchronization

Incremental sync uses the latest `completed` run where `failed_count = 0` and
`watermark_to` is present. It reads `write_date > watermark_from` and
`write_date <= watermark_to`. A missing baseline fails audibly and records a failed run.
Delete handling is not implemented.

## Pagination and Batching

The adapter fetches page size plus one record to determine `has_more`. The sync service
processes one page at a time and discards page-local relationship caches after that
page. Sale orders resolve contacts once per page. Sale order lines resolve sale orders
and products once per page.

## Transaction Boundaries

```mermaid
sequenceDiagram
    participant ERP as Odoo page
    participant Service as Sync service
    participant UOW as Unit of Work
    participant DB as Sync PostgreSQL
    ERP-->>Service: mapped read outcomes
    Service->>UOW: begin record transaction
    UOW->>DB: insert/update/unchanged
    UOW->>DB: commit
    Service->>UOW: begin log transaction on error
    UOW->>DB: rollback failed record
    UOW->>DB: persist safe error log
```

The whole run is not one transaction because independent records must survive
record-level failures.

## Error Isolation and Retry Behavior

| Error class                 | Retry        | Transaction outcome                       | Continues               | Evidence              | CLI behavior              |
| --------------------------- | ------------ | ----------------------------------------- | ----------------------- | --------------------- | ------------------------- |
| Odoo auth/config            | no           | no record transaction                     | no                      | stderr/log            | fatal `1` or invalid `64` |
| retryable XML-RPC transport | client retry | no record transaction until mapped        | after successful retry  | structured logs       | fatal if exhausted        |
| mapping/validation          | no           | no business write                         | yes                     | `sync_logs`           | may finish `2`            |
| unresolved reference        | no           | failed record rollback                    | yes                     | `sync_logs`           | may finish `2`            |
| database integrity          | no           | failed record rollback                    | yes where record-scoped | `sync_logs`           | may finish `2`            |
| orchestration fatal         | no           | active run finalized failed when possible | no                      | `sync_runs`           | `1`                       |
| cancellation                | no           | current record may commit                 | no new work             | `sync_runs` cancelled | `130`                     |
| concurrent sync             | no           | no new run row                            | no                      | warning event         | `75`                      |

## Run Tracking and Logging

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running
    running --> completed
    running --> completed_with_errors
    running --> failed
    running --> cancelled
```

`sync_runs` stores sync type, status, timestamps, watermarks, fetched, inserted,
updated, unchanged, failed, and bounded error summary. `sync_logs` stores safe
record-level errors. Structured logs are JSON by default and sanitize secrets and raw
payload details.

## Concurrency Control

The `SyncExecutionLock` port is implemented by `PostgresSyncExecutionLock`, which uses
`pg_try_advisory_lock` on a dedicated connection. Contention is non-blocking and returns
exit code `75`. See [Reliability and Recovery](technical/reliability-and-recovery.md).

## Recovery and Graceful Shutdown

After lock acquisition, stale `running` rows older than `SYNC_STALE_RUN_AFTER_SECONDS`
are marked `failed` without changing counters. Shutdown uses an injected flag; signal
handlers do not perform database I/O. The service finalizes observed cancellation as
`cancelled`.

## Security and Secret Handling

Settings validate URLs and reject credentials embedded in `ODOO_URL`. Sanitized settings
hide passwords. Logs and database error payloads are bounded and redact password, token,
authorization, email, and phone-like values. Backend runtime containers run as non-root
and Compose drops Linux capabilities for runtime backend services.

## Testing Strategy

Unit tests cover contracts, settings, mappers, payload sanitizer, CLI basics, and
repository helper behavior. PostgreSQL integration tests cover repositories, Unit of
Work, locks, and sync orchestration. Odoo and end-to-end tests cover live XML-RPC and
seeded sync behavior when the Compose stack is available. CI and local scripts run
static checks, tests, and dependency audit.

## CI Quality Gates

The backend workflow runs Ruff format, Ruff lint, mypy, unit tests, PostgreSQL
integration tests, and pip-audit. Task 008 requires stricter final coverage and E2E
gates than are currently proven in this evidence file.

## Extensibility

Replacing Odoo requires a new ERP adapter, adapter settings, raw response normalization,
mapper boundary, composition binding, and contract tests. Domain contracts, application
orchestration, repositories, and sync PostgreSQL schema can remain if the same internal
contracts are preserved.

Replacing PostgreSQL with MSSQL requires changing SQLAlchemy URL configuration, Alembic
dialect details, any dialect-specific repository behavior, the advisory-lock adapter,
integration tests, and container infrastructure. Domain, application services, and Odoo
mapping logic remain mostly unchanged.

## Performance and Scaling

Current processing is page-oriented and relationship lookups are page-scoped. For
hundreds of thousands of sale orders, profile page size, preserve keyset pagination,
consider streaming where appropriate, add bulk upsert or staged merge after profiling,
partition by stable source ranges, add scheduling outside this backend, add
metrics/tracing, implement delete reconciliation, add per-entity checkpoints, measure
indexes with production-like data, and apply retention to operational logs. See
[Performance and Quality Gates](technical/performance-and-quality-gates.md).

## Known Technical Limitations

- One-way Odoo-to-PostgreSQL sync.
- No delete propagation.
- No scheduler or queue.
- No HTTP API.
- Incremental sync depends on Odoo `write_date`.
- One active sync process.
- Per-record transactions trade throughput for isolation.
- No production observability stack.
- PostgreSQL advisory lock is database-specific.
