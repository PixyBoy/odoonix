# Odoonix Odoo Sync Backend

This project is the Python backend foundation for the Odoo synchronization
assessment. It defines settings, SQLAlchemy models, Alembic migrations, a
read-only Odoo XML-RPC adapter, persistence repositories, an explicit Unit of
Work, a sync engine, a CLI, structured logging, and tests.

It does not implement scheduling or an HTTP API.

## Python Version

Python 3.12.

## Dependency Management

```bash
uv sync --frozen --all-groups
uv lock
```

Runtime dependencies are installed from `uv.lock`. Do not add a backend
`requirements.txt`.

## Local Setup

```bash
cd sync_backend
uv sync --frozen --all-groups
```

## Configuration

The backend reads Sync database settings:

- `SYNC_DB_HOST`
- `SYNC_DB_PORT`
- `SYNC_DB_NAME`
- `SYNC_DB_USER`
- `SYNC_DB_PASSWORD`
- `SYNC_DB_ECHO`
- `SYNC_DB_POOL_SIZE`
- `SYNC_DB_MAX_OVERFLOW`
- `SYNC_DB_POOL_TIMEOUT_SECONDS`
- `SYNC_DB_POOL_RECYCLE_SECONDS`

It also reads Odoo XML-RPC settings:

- `ODOO_URL`
- `ODOO_DATABASE`
- `ODOO_USERNAME`
- `ODOO_PASSWORD`
- `ODOO_REQUEST_TIMEOUT_SECONDS`
- `ODOO_PAGE_SIZE`
- `ODOO_MAX_PAGE_SIZE`
- `ODOO_RETRY_ATTEMPTS`
- `ODOO_RETRY_BASE_DELAY_SECONDS`
- `ODOO_RETRY_MAX_DELAY_SECONDS`

Logging settings:

- `LOG_LEVEL`
- `LOG_FORMAT`
- `SYNC_ERROR_MESSAGE_MAX_LENGTH`
- `SYNC_ERROR_SUMMARY_MAX_LENGTH`
- `SYNC_LOG_PAYLOAD_MAX_DEPTH`

Passwords are excluded from sanitized diagnostics.

## Migrations

```bash
uv run alembic upgrade head
uv run alembic current
uv run alembic heads
uv run alembic check
uv run alembic downgrade base
```

Normal Compose startup runs migrations automatically through `sync-migrate`.

## CLI

```bash
python -m odoo_sync sync --full
python -m odoo_sync sync --incremental
python -m odoo_sync sync --full --page-size 100 --output json
python -m odoo_sync status
python -m odoo_sync status --run-id 1 --output json
```

## Tests

Unit tests:

```bash
uv run pytest -m unit -v
```

Adapter unit tests:

```bash
uv run pytest tests/unit/infrastructure/odoo -v
```

Persistence integration tests require PostgreSQL 15:

```bash
docker compose --profile test run --rm sync-backend-test \
  uv run pytest tests/integration/database -v
```

Live Odoo adapter tests require the Compose Odoo service and seed data.

```bash
docker compose --profile test run --rm sync-backend-test
docker compose --profile test run --rm sync-backend-test \
  uv run pytest -m odoo_integration -v
```

Sync integration tests:

```bash
docker compose --profile test run --rm sync-backend-test \
  uv run pytest tests/integration/sync -v
```

End-to-end tests:

```bash
docker compose --profile test run --rm sync-backend-test \
  uv run pytest tests/end_to_end -v
```

## Ruff

```bash
uv run ruff check .
uv run ruff format --check .
```

## MyPy

```bash
uv run mypy src tests
```
