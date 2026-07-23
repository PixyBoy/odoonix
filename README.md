# Dockerized Odoo-to-PostgreSQL Synchronization Backend

## Overview

This repository contains an Odoo 17 assessment environment and a Python backend that synchronizes selected Odoo records into a separate PostgreSQL database. The stack runs an isolated Odoo service, initializes required modules, creates deterministic test data, reads Odoo data over XML-RPC, maps records to immutable internal models, and persists them with idempotent upserts.

The implemented synchronization covers Contacts, Products, Sale Orders, and Sale Order Lines. It supports full and incremental runs, page-oriented reads, per-record error isolation, sync-run summaries, safe database error logs, concurrent-run rejection, stale-run recovery, and graceful cancellation.

## Delivered Capabilities

- Docker Compose environment for Odoo 17, Odoo PostgreSQL, sync PostgreSQL, migration, seed, sync, and backend test services.
- Idempotent Odoo seed data under external-ID namespace `odoonix_sync_seed`.
- XML-RPC Odoo adapter with authentication, bounded retry, keyset pagination, and UTC write-date windows.
- Immutable domain contracts for contacts, products, sale orders, and sale order lines.
- SQLAlchemy repositories and Unit of Work backed by Alembic migrations.
- Idempotent insert, update, and unchanged detection by Odoo ID.
- Incremental sync from the latest successful zero-error run.
- Per-record transaction isolation and sanitized `sync_logs`.
- PostgreSQL advisory lock for one active sync process.
- Stale `running` run reconciliation after lock acquisition.
- Structured JSON logging by default.
- Unit and PostgreSQL-backed integration tests.

## Architecture Summary

```mermaid
flowchart TD
    OdooDB["Odoo PostgreSQL"] --> Odoo["Odoo 17"]
    Odoo -->|"XML-RPC search_read"| Backend["Python Sync Backend<br/>Mapping / Services<br/>Ports / Adapters<br/>Repositories / Unit of Work"]
    Backend --> SyncDB["Sync PostgreSQL"]
```

The backend follows a Ports and Adapters structure: domain contracts are independent, application services depend on ports, infrastructure implements those ports, and `odoo_sync.bootstrap` wires concrete settings, adapters, logging, database sessions, signal handling, and locks.

## Technology Stack

- Odoo 17 Docker image
- PostgreSQL 15 for Odoo and sync storage
- Python 3.12
- SQLAlchemy 2
- Alembic
- Pydantic settings
- structlog
- pytest, pytest-cov, Ruff, mypy, pip-audit
- Docker Compose v2
- uv package manager

## Prerequisites

- Docker Engine
- Docker Compose v2
- Git
- Optional local backend checks: Python 3.12 and uv

## Quick Start

Create a local environment file:

```bash
cp .env.example .env
```

The values in `.env.example` are local-development values only. Replace passwords and host bindings before using this outside a local assessment environment.

Start the complete stack:

```bash
docker compose up --build
```

Successful startup keeps `odoo-db`, `odoo`, and `sync-db` running. The one-shot services `odoo-init`, `odoo-seed`, `sync-migrate`, and `sync` run through Compose dependency conditions. The default `sync` service performs one full synchronization automatically after Odoo is healthy, seed data is complete, and migrations have run.

Odoo is available at `http://localhost:8069` by default. The local database name is `odoo`, and local administrator credentials come from `.env.example`.

Stop services:

```bash
docker compose down
```

Delete local Odoo and sync database data intentionally:

```bash
docker compose down --volumes --remove-orphans
```

Warning: the command above deletes local Odoo, Odoo filestore, and sync PostgreSQL volumes for this Compose project.

## Service Topology

| Service | Responsibility | Source | Depends on | Readiness | Type | Host port |
|---|---|---|---|---|---|---|
| `odoo-db` | Odoo database | `postgres:15` | none | `pg_isready` | long-running | `127.0.0.1:${ODOO_DB_HOST_PORT:-5433}` |
| `odoo-init` | Initialize Odoo database/modules | `odoo:17.0` | `odoo-db` healthy | successful exit | one-shot | none |
| `odoo` | Odoo web and XML-RPC service | `odoo:17.0` | `odoo-init` completed | HTTP login health check | long-running | `${ODOO_HTTP_HOST:-0.0.0.0}:${ODOO_HTTP_PORT:-8069}` |
| `odoo-seed` | Create deterministic seed records | `odoo:17.0` | `odoo` healthy | successful exit | one-shot | none |
| `sync-db` | Sync target database | `postgres:15` | none | `pg_isready` | long-running | `127.0.0.1:${SYNC_DB_HOST_PORT:-5434}` |
| `sync-migrate` | Apply Alembic migrations | `sync_backend` runtime image | `sync-db` healthy | successful exit | one-shot | none |
| `sync` | Run one backend sync | `sync_backend` runtime image | `odoo-seed`, `sync-migrate` completed | process exit code | one-shot | none |
| `sync-backend-test` | Containerized backend tests | `sync_backend` test image | `sync-db`, `odoo`, `odoo-seed` | process exit code | one-shot profile | none |

## Test Data

The Odoo seed uses namespace `odoonix_sync_seed` and is idempotent. Rerunning it updates or verifies the same deterministic records instead of creating duplicates:

- 5 Contacts
- 5 Products
- 3 Sale Orders
- 6 Sale Order Lines

## Running Synchronization

Manual full sync:

```bash
docker compose run --rm sync python -m odoo_sync sync --full
```

Manual incremental sync:

```bash
docker compose run --rm sync python -m odoo_sync sync --incremental
```

Inspect latest sync run:

```bash
docker compose run --rm sync python -m odoo_sync status
```

Inspect a specific run:

```bash
docker compose run --rm sync python -m odoo_sync status --run-id 1
```

Validate seeded data through the seed script:

```bash
docker compose run --rm odoo-seed python3 /seed/seed_odoo.py verify
```

Verify idempotency by running the full sync twice. The second successful run should report zero inserted and zero updated records for already-synchronized seed data.

## Running Tests and Quality Checks

Backend verification script:

```bash
./scripts/verify_backend.sh
```

Individual backend checks:

```bash
cd sync_backend
uv sync --frozen --all-groups
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest -m unit
uv run pytest -m integration
uv run pytest -m performance
uv run pytest -m e2e
uv run pytest --cov=odoo_sync --cov-branch --cov-report=term-missing --cov-report=xml
uv run pip-audit
uv run alembic current
```

Run-specific evidence belongs in [Acceptance Evidence](docs/ACCEPTANCE_EVIDENCE.md).

## Configuration

Complete configuration is documented in [User Documentation](docs/USER_DOCUMENTATION.md#configuration-reference). Important settings include:

| Area | Variables |
|---|---|
| Odoo access | `ODOO_URL`, `ODOO_DATABASE`, `ODOO_USERNAME`, `ODOO_PASSWORD` |
| Sync database | `SYNC_DB_HOST`, `SYNC_DB_PORT`, `SYNC_DB_NAME`, `SYNC_DB_USER`, `SYNC_DB_PASSWORD` |
| Pagination | `ODOO_PAGE_SIZE`, `ODOO_MAX_PAGE_SIZE` |
| Retry policy | `ODOO_RETRY_ATTEMPTS`, `ODOO_RETRY_BASE_DELAY_SECONDS`, `ODOO_RETRY_MAX_DELAY_SECONDS` |
| Logging | `LOG_LEVEL`, `LOG_FORMAT` |
| Reliability | `SYNC_LOCK_KEY`, `SYNC_STALE_RUN_AFTER_SECONDS` |

## Documentation Index

- [Technical Documentation](docs/TECHNICAL_DOCUMENTATION.md)
- [User Documentation](docs/USER_DOCUMENTATION.md)
- [Architecture Decisions](docs/ARCHITECTURE_DECISIONS.md)
- [Technical Defense](docs/TECHNICAL_DEFENSE.md)
- [Acceptance Evidence](docs/ACCEPTANCE_EVIDENCE.md)
- [Reliability and Recovery](docs/technical/reliability-and-recovery.md)
- [Performance and Quality Gates](docs/technical/performance-and-quality-gates.md)

## Known Limitations

- Synchronization is one-way from Odoo to the sync database.
- Odoo deletions are not propagated.
- No scheduler, worker queue, public HTTP API, metrics stack, or tracing stack is included.
- Incremental sync depends on Odoo `write_date`.
- One sync process can run at a time.
- Per-record transactions favor isolation over maximum throughput.
- PostgreSQL advisory locking is infrastructure-specific.
- The deterministic seed dataset is intentionally small.
- `.env.example` contains local-development credentials only.

## License or Repository Inheritance Note

This repository inherits the upstream Odoo/OCA repository structure and licensing conventions. See [LICENSE](LICENSE) and individual Odoo addon manifests for module-specific license metadata.
