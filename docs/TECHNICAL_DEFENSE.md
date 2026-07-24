# Technical Defense

## One-Sentence Summary

The project delivers a Dockerized Odoo 17 to PostgreSQL synchronization backend that
reads Odoo data through XML-RPC, maps it into immutable internal contracts, and persists
it idempotently with per-record isolation and auditable run tracking.

## Architecture Defense

The design uses Ports and Adapters because the volatile boundaries are Odoo XML-RPC and
PostgreSQL. The domain layer has no infrastructure dependency. The application service
coordinates synchronization through ports. Infrastructure implements XML-RPC reading,
SQLAlchemy repositories, Unit of Work, logging, and PostgreSQL advisory locking. The
composition root wires concrete implementations from validated settings.

## Why XML-RPC

XML-RPC is built into Odoo 17 and avoids adding a custom Odoo API module. It is enough
for deterministic polling of Contacts, Products, Sale Orders, and Sale Order Lines.

## Why Odoo ID Uniqueness

Each synchronized table has an internal primary key and a unique source `odoo_id`. The
repository checks whether a source record exists, compares persisted values, and
classifies the outcome as inserted, updated, or unchanged. The unique constraint is the
final duplicate-prevention boundary.

## Why Per-Record Transactions

Per-record Unit of Work transactions let one bad record roll back without losing earlier
or later records. This is deliberate: the assignment values recoverability and
auditability more than bulk throughput.

## Why Keyset Pagination

The adapter orders Odoo records by `id asc` and advances with `id > after_id`. This
avoids offset drift and avoids loading an entire Odoo model into memory.

## Why Incremental Windows Use UTC

Odoo `write_date` values are normalized to UTC. Incremental sync uses a lower exclusive
and upper inclusive window: `write_date > watermark_from` and
`write_date <= watermark_to`. The baseline is the latest `completed` run with zero
failed records.

## Why Advisory Locking

The sync lock must be non-blocking and survive process crashes. PostgreSQL session
advisory locks fit that requirement because a closed connection releases the lock
automatically. The application still sees only a `SyncExecutionLock` port.

## Error Handling Defense

Mapping and persistence errors become record-level failures where safe. They are logged
with bounded sanitized context and processing continues. Fatal conditions include
invalid source ordering, missing incremental baseline, infrastructure failures outside
per-record handling, or inability to persist audit logs.

## Known Limitations and Follow-Ups

- One-way sync only: add a deliberate reverse-sync or reconciliation design before
  writing to Odoo.
- No delete propagation: add tombstone or periodic reconciliation logic.
- No scheduler: add an external scheduler or worker orchestrator outside the backend
  core.
- No production metrics stack: add metrics and tracing after defining operational SLOs.
- XML-RPC polling: replace with a queue/event model only when production load requires
  it.
- Per-record transactions: profile first, then introduce staged bulk merges while
  preserving per-record evidence.
