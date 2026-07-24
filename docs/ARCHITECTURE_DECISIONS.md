# Architecture Decisions

## ADR 1: Use Docker Compose for the Assessment Runtime

Decision: run Odoo, Odoo PostgreSQL, sync PostgreSQL, migrations, seed, sync, and tests
through Docker Compose.

Reason: the evaluator can reproduce the same local topology without installing Odoo
manually. Compose health checks and `depends_on` conditions make initialization order
explicit.

Tradeoff: Compose is suitable for local assessment and CI smoke tests, not a production
orchestrator.

## ADR 2: Use XML-RPC for Odoo Integration

Decision: read Odoo records through XML-RPC `search_read`.

Reason: XML-RPC is available in Odoo 17 without adding an Odoo-side API module. It keeps
the sync backend external and read-only.

Tradeoff: XML-RPC polling is less efficient than event-driven ingestion for large
production workloads.

## ADR 3: Keep Domain Contracts Immutable

Decision: map raw Odoo dictionaries into immutable dataclasses before persistence.

Reason: this gives the application and repositories a stable internal contract
independent of XML-RPC response shapes.

Tradeoff: changes to synchronized fields require mapper and contract changes.

## ADR 4: Apply Ports and Adapters

Decision: the application service depends on `ERPReader`, `UnitOfWorkFactory`, clock,
shutdown, sanitizer, and `SyncExecutionLock` ports.

Reason: orchestration stays testable without Odoo or PostgreSQL, while infrastructure
adapters can be swapped at the composition root.

Tradeoff: there are more small interfaces than a direct script-style sync.

## ADR 5: Persist One Record Per Unit of Work

Decision: each record is inserted, updated, or classified unchanged in its own
transaction.

Reason: a bad record should not roll back independent records in the same page or run.

Tradeoff: per-record commits reduce peak throughput compared with bulk database merge
strategies.

## ADR 6: Use Odoo ID as the Idempotency Key

Decision: each synchronized business table has a unique Odoo ID constraint and
repositories compare persisted values field by field.

Reason: Odoo IDs are stable source identifiers and database uniqueness is the final
duplicate-prevention boundary.

Tradeoff: cross-database migration or Odoo export/import scenarios require a deliberate
source identity strategy.

## ADR 7: Use Keyset Pagination

Decision: pages are ordered by Odoo `id asc` and subsequent pages use `id > after_id`.

Reason: keyset pagination avoids offset drift and avoids materializing full Odoo models.

Tradeoff: safe cursor progression depends on ordered unique source IDs.

## ADR 8: Use UTC Incremental Windows

Decision: incremental sync uses the latest successful zero-error run's `watermark_to`,
then reads `write_date > watermark_from` and `write_date <= watermark_to`.

Reason: this creates deterministic bounded windows and avoids advancing from failed or
partially failed baselines.

Tradeoff: updates with identical write timestamps at exact boundaries rely on Odoo
timestamp behavior; delete reconciliation is not implemented.

## ADR 9: Use PostgreSQL Advisory Locking

Decision: production concurrency control uses `pg_try_advisory_lock` on a dedicated
SQLAlchemy connection.

Reason: non-blocking lock acquisition prevents overlapping sync runs without creating
cleanup-sensitive lock rows.

Tradeoff: replacing PostgreSQL requires a new `SyncExecutionLock` adapter.
