# Sync Database

The project uses two PostgreSQL databases with separate responsibilities:

- `odoo-db` stores Odoo application data and is owned by Odoo.
- `sync-db` stores backend synchronization state and mirrored Odoo entities.

The backend must never store its internal state in `odoo-db`, and Odoo must not use
`sync-db`.

## Tables

- `contacts`: mirrored Odoo contacts.
- `products`: mirrored sellable Odoo products.
- `sale_orders`: mirrored Odoo sale orders.
- `sale_order_lines`: mirrored sale order lines.
- `sync_runs`: future synchronization run metadata.
- `sync_logs`: future per-entity synchronization events.

## Relationships

```mermaid
erDiagram
    contacts ||--o{ sale_orders : "customer"
    sale_orders ||--o{ sale_order_lines : "lines"
    products ||--o{ sale_order_lines : "product"
    sync_runs ||--o{ sync_logs : "logs"
```

`contacts.id` to `sale_orders.customer_id` uses `ON DELETE RESTRICT`. `sale_orders.id`
to `sale_order_lines.sale_order_id` uses `ON DELETE CASCADE`. `products.id` to
`sale_order_lines.product_id` uses `ON DELETE RESTRICT`. `sync_runs.id` to
`sync_logs.sync_run_id` uses `ON DELETE CASCADE`.

## Idempotency

Mirrored Odoo entity tables use unique `odoo_id` values. Odoo-generated order numbers
are stored for diagnostics and display, but are not the idempotency key.

## Precision

Money uses `NUMERIC(16,2)`. Quantities use `NUMERIC(16,4)`. The ORM maps these values to
`Decimal`, not `float`.

## Timestamps

Odoo-sourced tables include nullable timezone-aware `odoo_write_date`. `created_at` and
`updated_at` are timezone-aware and default to PostgreSQL timestamps. A database trigger
keeps `updated_at` current on updates.

## Migrations

Alembic owns schema changes. Production startup runs `alembic upgrade head` through the
one-shot `sync-migrate` service. `Base.metadata.create_all()` is not used because
migrations provide reviewable, repeatable, downgradeable schema changes.

## Test Isolation

Integration tests use PostgreSQL 15 and create only the dedicated `odoo_sync_test`
database. Tests reject the production Sync database name and the `odoo-db` host.

## Current Scope Exclusions

This task does not include Odoo API integration, mapping, repositories, synchronization
orchestration, retries, HTTP endpoints, or backend application commands.
