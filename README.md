
<!-- /!\ Non OCA Context : Set here the badge of your runbot / runboat instance. -->
[![Pre-commit Status](https://github.com/odoonix/education/actions/workflows/pre-commit.yml/badge.svg?branch=17.0)](https://github.com/odoonix/education/actions/workflows/pre-commit.yml?query=branch%3A17.0)
[![Build Status](https://github.com/odoonix/education/actions/workflows/test.yml/badge.svg?branch=17.0)](https://github.com/odoonix/education/actions/workflows/test.yml?query=branch%3A17.0)
[![codecov](https://codecov.io/gh/odoonix/education/branch/17.0/graph/badge.svg)](https://codecov.io/gh/odoonix/education)
<!-- /!\ Non OCA Context : Set here the badge of your translation instance. -->

<!-- /!\ do not modify above this line -->

# Education, moderl education management system

Education management tools

<!-- /!\ do not modify below this line -->

<!-- prettier-ignore-start -->

[//]: # (addons)

This part will be replaced when running the oca-gen-addons-table script from OCA/maintainer-tools.

[//]: # (end addons)

<!-- prettier-ignore-end -->

## Licenses

This repository is licensed under [AGPL-3.0](LICENSE).

However, each module can have a totally different license, as long as they adhere to Odoonix
policy. Consult each module's `__manifest__.py` file, which contains a `license` key
that explains its license.

----
<!-- /!\ Non OCA Context : Set here the full description of your organization. -->

## Synchronization Assessment Infrastructure

This repository includes a Docker Compose environment and deterministic Odoo
test-data seeding for the synchronization assessment.

### Prerequisites

- Docker Engine
- Docker Compose v2

### Initial Startup

```bash
docker compose up --build
```

This initializes Odoo, seeds deterministic data, runs `sync-migrate`, and runs
one full sync through the `sync` service.

### Backend Verification

```bash
./scripts/verify_backend.sh
```

Technical notes:

- [Reliability and recovery](docs/technical/reliability-and-recovery.md)
- [Performance and quality gates](docs/technical/performance-and-quality-gates.md)

### Detached Startup

```bash
docker compose up --build -d
```

### Service Status

```bash
docker compose ps
```

### Logs

```bash
docker compose logs -f odoo
docker compose logs odoo-init
docker compose logs odoo-seed
docker compose logs -f odoo-db
docker compose logs -f sync-db
docker compose logs sync
```

### Odoo Access

Open Odoo at:

```text
http://localhost:8069
```

### Database Access

Odoo PostgreSQL:

- Host access: `127.0.0.1:5433`
- Compose access: `odoo-db:5432`
- Default database: `odoo`
- Default user: `odoo`

Sync PostgreSQL:

- Host access: `127.0.0.1:5434`
- Compose access: `sync-db:5432`
- Default database: `odoonix_sync`
- Default user: `sync`

The Odoo service uses only `odoo-db`. The synchronization backend uses only
`sync-db` for its own internal data.

### Shutdown

```bash
docker compose down
```

### Destructive Reset

This deletes all local Odoo and Sync database data stored in Compose volumes.

```bash
docker compose down --volumes
```

### Service Responsibilities

- `odoo-db`: PostgreSQL 15 database dedicated to Odoo.
- `odoo-init`: One-shot Odoo database initialization and standard module
  installation.
- `odoo`: Long-running Odoo 17 application service.
- `odoo-seed`: One-shot XML-RPC seeder for deterministic assessment data.
- `sync-db`: PostgreSQL 15 database for the Python sync backend.
- `sync-migrate`: One-shot Alembic migration runner for Sync PostgreSQL.
- `sync`: One-shot Odoo-to-Sync PostgreSQL synchronization CLI.

### Environment Variables

Copy `.env.example` to `.env` only for local overrides. Compose also has
development defaults, so the stack can start without a `.env` file.

All example credentials are development-only. Replace them before using this
outside local development.

### Seed Purpose

The seed dataset supports the Odoo-to-PostgreSQL synchronization assessment by
providing controlled Odoo Contacts, Products, Sale Orders, and Sale Order Lines.

### Automatic Seeding

```bash
docker compose up --build
```

`odoo-seed` runs once after `odoo` becomes healthy. It exits successfully only
after the dataset is seeded and verified through Odoo XML-RPC.

### Manual Seeding

```bash
docker compose run --rm odoo-seed
```

### Sync Database Migrations

```bash
docker compose run --rm sync-migrate
```

### Synchronization CLI

```bash
docker compose run --rm sync python -m odoo_sync sync --full --output json
docker compose run --rm sync python -m odoo_sync sync --incremental --output json
docker compose run --rm sync python -m odoo_sync status --output json
```

### Backend Tests

```bash
docker compose --profile test run --rm sync-backend-test
```

Persistence integration tests can be selected independently:

```bash
docker compose --profile test run --rm sync-backend-test \
  uv run pytest tests/integration/database -v
```

Live Odoo adapter tests can be selected independently:

```bash
docker compose --profile test run --rm sync-backend-test \
  uv run pytest -m odoo_integration -v
```

Sync integration and end-to-end tests can be selected independently:

```bash
docker compose --profile test run --rm sync-backend-test \
  uv run pytest tests/integration/sync -v
docker compose --profile test run --rm sync-backend-test \
  uv run pytest tests/end_to_end -v
```

The backend test container uses `http://odoo:8069` for XML-RPC access and waits
for successful `odoo-seed` completion before running.

### Dataset Verification

```bash
docker compose run --rm odoo-seed \
  python3 /seed/seed_odoo.py verify
```

### Dataset Contents

- Five Contacts
- Five sellable Products
- Three Sale Orders
- Six Sale Order Lines
- Expected Sale Order states: Draft, Sale, and Cancelled

### Seed Idempotency

Every seeded record is tracked through deterministic Odoo external identifiers
under `odoonix_sync_seed`. Repeated runs resolve those identifiers, compare the
controlled fields, create missing records, update changed records, and leave
matching records unchanged. Repeated execution does not create duplicates.

### Current Scope

The synchronization engine supports full sync, incremental sync, per-record
transaction isolation, sync run tracking, sync log errors, structured JSON logs,
and a one-shot Docker CLI. Deletion synchronization and scheduling are outside
scope.
