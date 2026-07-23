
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

This repository includes a Docker Compose environment for the synchronization
assessment. The current scope is infrastructure only.

### Prerequisites

- Docker Engine
- Docker Compose v2

### Initial Startup

```bash
docker compose up --build
```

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
docker compose logs -f odoo-db
docker compose logs -f sync-db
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

The Odoo service uses only `odoo-db`. The future synchronization backend should
use only `sync-db` for its own internal data.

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
- `sync-db`: PostgreSQL 15 database reserved for the future Python sync backend.

### Environment Variables

Copy `.env.example` to `.env` only for local overrides. Compose also has
development defaults, so the stack can start without a `.env` file.

All example credentials are development-only. Replace them before using this
outside local development.

### Current Scope

This task does not include:

- Test-data seeding
- Python synchronization logic
- Backend database schema
- Alembic migrations
- API integration
- Automated synchronization
