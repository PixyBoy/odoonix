# User Documentation

## Purpose

This guide explains how to run and operate the local Odoo-to-PostgreSQL synchronization
environment.

## Supported Environment

Tested tooling for local use:

- Docker Engine
- Docker Compose v2
- Git
- Python 3.12 and uv for local non-container backend checks

## Prerequisites

Install Docker, Docker Compose v2, and Git. Install uv only if you plan to run backend
checks directly on the host.

## First-Time Setup

```bash
git clone https://github.com/PixyBoy/odoonix.git
cd odoonix
git checkout feature/odoo-backend-sync
cp .env.example .env
docker compose up --build
docker compose run --rm odoo-seed python3 /seed/seed_odoo.py verify
docker compose run --rm sync python -m odoo_sync status
```

The first `docker compose up --build` already runs one full sync through the default
`sync` service.

## Starting the Environment

```bash
docker compose up --build
```

Long-running services after a successful start are `odoo-db`, `odoo`, and `sync-db`.
One-shot services initialize Odoo, seed data, migrate the sync database, and run the
default full sync.

## Accessing Odoo

Open `http://localhost:8069`. The local database is `odoo` by default. Local
administrator login values come from `.env.example` and are for local development only.
The Compose setup mounts repository addons and initializes the configured Odoo database
before the `odoo` service becomes healthy.

Contacts can be inspected under Contacts, products under Inventory or Sales product
menus when available, and sale orders under Sales.

## Initial Test Data

The seed creates deterministic data in namespace `odoonix_sync_seed`:

- 5 Contacts
- 5 Products
- 3 Sale Orders
- 6 Sale Order Lines

Verify it:

```bash
docker compose run --rm odoo-seed python3 /seed/seed_odoo.py verify
```

## Running a Full Sync

```bash
docker compose run --rm sync python -m odoo_sync sync --full
```

Expected text output shape:

```text
sync_run_id=1 status=completed fetched=... inserted=... updated=... unchanged=... failed=0
```

The run summary is stored in `sync_runs`.

## Running an Incremental Sync

```bash
docker compose run --rm sync python -m odoo_sync sync --incremental
```

Incremental sync requires a previous `completed` run with zero failed records. It uses
the previous `watermark_to` as its lower exclusive boundary.

## Re-Running After Errors

Full sync is safe to rerun. Existing Odoo IDs are compared against stored values.
Unchanged records are counted without update. If another sync is active, the command
exits with code `75` and does not create a new `sync_runs` row.

## Viewing Results

Latest status:

```bash
docker compose run --rm sync python -m odoo_sync status
```

Read-only table counts:

```bash
docker compose exec sync-db psql -U sync -d odoonix_sync -c "select 'contacts' as table_name, count(*) from contacts union all select 'products', count(*) from products union all select 'sale_orders', count(*) from sale_orders union all select 'sale_order_lines', count(*) from sale_order_lines order by table_name;"
```

Recent sync runs:

```bash
docker compose exec sync-db psql -U sync -d odoonix_sync -c "select id, sync_type, status, fetched_count, inserted_count, updated_count, unchanged_count, failed_count from sync_runs order by id desc limit 10;"
```

Errors for recent runs:

```bash
docker compose exec sync-db psql -U sync -d odoonix_sync -c "select id, sync_run_id, entity_type, odoo_id, operation, error_type from sync_logs order by id desc limit 50;"
```

## Viewing Logs

```bash
docker compose logs sync
docker compose logs odoo-seed
docker compose logs sync-migrate
```

Logs are JSON by default for the backend.

## Running Tests

Backend verification script:

```bash
./scripts/verify_backend.sh
```

Host-level checks:

```bash
cd sync_backend
uv sync --frozen --all-groups
uv run pytest -m unit
uv run pytest -m integration
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pip-audit
```

## Stopping and Resetting

Stop containers:

```bash
docker compose down
```

Remove local volumes:

```bash
docker compose down --volumes --remove-orphans
```

Warning: removing volumes deletes local Odoo database data, Odoo filestore data, and
sync database data for this Compose project.

## Configuration Reference

| Variable                             | Required | Default               | Format or range                                 | Secret | Purpose                             | Service                          |
| ------------------------------------ | -------- | --------------------- | ----------------------------------------------- | ------ | ----------------------------------- | -------------------------------- |
| `ODOO_ADMIN_PASSWORD`                | optional | local dev value       | non-empty string                                | yes    | Odoo admin password                 | `odoo-init`, `odoo`, `odoo-seed` |
| `ODOO_HTTP_HOST`                     | optional | `0.0.0.0`             | host/IP                                         | no     | Odoo host bind                      | `odoo`                           |
| `ODOO_HTTP_PORT`                     | optional | `8069`                | TCP port                                        | no     | Odoo host port                      | `odoo`                           |
| `ODOO_URL`                           | optional | `http://odoo:8069`    | absolute http/https URL without credentials     | no     | XML-RPC base URL                    | `odoo-seed`, `sync`              |
| `ODOO_DATABASE`                      | optional | `odoo`                | non-empty string                                | no     | Odoo database name                  | `odoo-seed`, `sync`              |
| `ODOO_ADMIN_LOGIN`                   | optional | `admin`               | non-empty string                                | no     | seed login                          | `odoo-seed`                      |
| `ODOO_SEED_NAMESPACE`                | optional | `odoonix_sync_seed`   | non-empty string                                | no     | deterministic external-ID namespace | `odoo-seed`                      |
| `ODOO_SEED_RETRY_ATTEMPTS`           | optional | `5`                   | integer >= 1                                    | no     | seed retry attempts                 | `odoo-seed`                      |
| `ODOO_SEED_RETRY_BASE_DELAY_SECONDS` | optional | `1`                   | number > 0                                      | no     | seed retry base delay               | `odoo-seed`                      |
| `ODOO_USERNAME`                      | optional | `admin`               | non-empty string                                | no     | sync login                          | `sync`                           |
| `ODOO_PASSWORD`                      | optional | local dev value       | non-empty string                                | yes    | sync password                       | `sync`                           |
| `ODOO_REQUEST_TIMEOUT_SECONDS`       | optional | `10`                  | number > 0                                      | no     | XML-RPC timeout                     | `sync`                           |
| `ODOO_PAGE_SIZE`                     | optional | `200`                 | integer 1-1000                                  | no     | sync page size                      | `sync`                           |
| `ODOO_MAX_PAGE_SIZE`                 | optional | `1000`                | integer 1-1000                                  | no     | max accepted page size              | `sync`                           |
| `ODOO_RETRY_ATTEMPTS`                | optional | `3`                   | integer >= 1                                    | no     | XML-RPC retry attempts              | `sync`                           |
| `ODOO_RETRY_BASE_DELAY_SECONDS`      | optional | `0.2`                 | number > 0                                      | no     | retry base delay                    | `sync`                           |
| `ODOO_RETRY_MAX_DELAY_SECONDS`       | optional | `2`                   | number > 0 and >= base                          | no     | retry max delay                     | `sync`                           |
| `ODOO_DB_NAME`                       | optional | `odoo`                | non-empty string                                | no     | Odoo PostgreSQL database            | `odoo-db`                        |
| `ODOO_DB_USER`                       | optional | `odoo`                | non-empty string                                | no     | Odoo PostgreSQL user                | `odoo-db`, `odoo`                |
| `ODOO_DB_PASSWORD`                   | optional | local dev value       | non-empty string                                | yes    | Odoo PostgreSQL password            | `odoo-db`, `odoo`                |
| `SYNC_DB_HOST`                       | optional | `sync-db`             | non-empty host, not `odoo-db`                   | no     | sync PostgreSQL host                | `sync`, `sync-migrate`           |
| `SYNC_DB_PORT`                       | optional | `5432`                | TCP port 1-65535                                | no     | sync PostgreSQL port                | `sync`, `sync-migrate`           |
| `SYNC_DB_NAME`                       | optional | `odoonix_sync`        | non-empty string                                | no     | sync PostgreSQL database            | `sync-db`, `sync`                |
| `SYNC_DB_USER`                       | optional | `sync`                | non-empty string                                | no     | sync PostgreSQL user                | `sync-db`, `sync`                |
| `SYNC_DB_PASSWORD`                   | optional | local dev value       | non-empty string                                | yes    | sync PostgreSQL password            | `sync-db`, `sync`                |
| `SYNC_DB_ECHO`                       | optional | `false`               | boolean                                         | no     | SQLAlchemy echo                     | `sync`                           |
| `SYNC_DB_POOL_SIZE`                  | optional | `5`                   | integer >= 1                                    | no     | connection pool size                | `sync`                           |
| `SYNC_DB_MAX_OVERFLOW`               | optional | `10`                  | integer >= 0                                    | no     | pool overflow                       | `sync`                           |
| `SYNC_DB_POOL_TIMEOUT_SECONDS`       | optional | `30`                  | integer >= 1                                    | no     | pool timeout                        | `sync`                           |
| `SYNC_DB_POOL_RECYCLE_SECONDS`       | optional | `1800`                | integer >= 1                                    | no     | pool recycle                        | `sync`                           |
| `SYNC_LOCK_KEY`                      | optional | `6809341721997645011` | signed 64-bit integer                           | no     | PostgreSQL advisory lock key        | `sync`                           |
| `SYNC_STALE_RUN_AFTER_SECONDS`       | optional | `900`                 | integer >= 60                                   | no     | stale running-run cutoff            | `sync`                           |
| `LOG_LEVEL`                          | optional | `INFO`                | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | no     | backend log level                   | `sync`                           |
| `LOG_FORMAT`                         | optional | `json`                | `json` or `console`                             | no     | backend log format                  | `sync`                           |
| `SYNC_ERROR_MESSAGE_MAX_LENGTH`      | optional | `500`                 | integer 50-5000                                 | no     | bounded log message length          | `sync`                           |
| `SYNC_ERROR_SUMMARY_MAX_LENGTH`      | optional | `1000`                | integer 50-10000                                | no     | bounded run summary length          | `sync`                           |
| `SYNC_LOG_PAYLOAD_MAX_DEPTH`         | optional | `3`                   | integer 1-10                                    | no     | safe payload nesting depth          | `sync`                           |
| `ODOO_DB_HOST_PORT`                  | optional | `5433`                | TCP port                                        | no     | local Odoo DB bind                  | `odoo-db`                        |
| `SYNC_DB_HOST_PORT`                  | optional | `5434`                | TCP port                                        | no     | local sync DB bind                  | `sync-db`                        |

## Exit-Code Reference

| Code | Meaning                          |
| ---: | -------------------------------- |
|    0 | completed                        |
|    1 | fatal operational failure        |
|    2 | completed with record errors     |
|   64 | invalid command or configuration |
|   75 | another sync is already running  |
|  130 | cancelled                        |

## Troubleshooting

- Odoo is not healthy: inspect `docker compose logs odoo-init odoo`.
- Seed verification fails: rerun
  `docker compose run --rm odoo-seed python3 /seed/seed_odoo.py verify`.
- Incremental sync reports no baseline: run a successful full sync first.
- Sync exits `75`: wait for the active sync to finish and retry.
- Database connection fails from host checks: ensure `sync-db` is running and
  `SYNC_DB_HOST_PORT` is bound to localhost.

## Data-Safety Notes

This project uses local-development credentials by default. Do not reuse them in
production. Do not run volume-removal commands unless you intend to delete local test
data. The sync database is separate from the Odoo database, and the backend reads Odoo
data without writing business changes back to Odoo.
