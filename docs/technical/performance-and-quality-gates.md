# Sync Performance and Quality Gates

The sync engine processes Odoo data page by page. It does not materialize a full Odoo model
in memory, and it keeps the page size validated between `1` and `1000`. The default page
size is `200`.

## Pagination

Odoo reads use keyset pagination through the adapter contract. The application receives a
typed page, persists each record independently, then discards page-local data before moving
to the next page.

## Relationship Resolution

Sale orders and sale order lines resolve required relationships once per page:

- sale orders resolve contact IDs in one lookup per page
- sale order lines resolve sale-order IDs in one lookup per page
- sale order lines resolve product IDs in one lookup per page

Unresolved relationships remain record-level failures and are logged through the existing
safe `sync_logs` path.

## Indexes

The schema includes indexes for the synchronization workload:

- unique Odoo ID constraints for business entities
- foreign-key indexes for sale-order relationships
- `ix_sale_orders_order_date`
- `ix_sync_runs_status_started_at`
- `ix_sync_runs_started_at`
- `ix_sync_logs_sync_run_id`
- `ix_sync_logs_sync_run_id_entity_type_status`

## Local Verification

The authoritative local entry point is:

```bash
./scripts/verify_backend.sh
```

It validates Compose configuration, frozen dependencies, Ruff, mypy, unit tests,
PostgreSQL-backed integration tests, coverage output, and dependency auditing when
`pip-audit` is available in the environment.

Wall-clock runtime is diagnostic only. The useful performance signal is bounded memory,
page-scoped dependency resolution, exact counters, and SQL statement growth proportional
to record and page counts.

## Current Limits

The backend still uses per-record persistence transactions by design. For hundreds of
thousands of sale orders, the next scaling steps are larger page sizes, measured statement
budgets, and batch insert/update primitives that preserve record-level error reporting.
