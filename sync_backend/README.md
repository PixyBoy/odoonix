# Odoonix Odoo Sync Backend

This project is the Python database foundation for the Odoo synchronization
assessment. It defines settings, SQLAlchemy models, Alembic migrations, and
tests for the dedicated Sync PostgreSQL database.

It does not implement Odoo API access, mappers, repositories, orchestration, or
synchronization jobs yet.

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

The backend reads only Sync database settings:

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

## Tests

Unit tests:

```bash
uv run pytest -m unit -v
```

Integration tests require PostgreSQL 15:

```bash
docker compose --profile test run --rm sync-backend-test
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
