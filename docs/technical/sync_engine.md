# Sync Engine

The sync engine composes the read-only Odoo adapter with repository-backed
PostgreSQL persistence. It runs contacts, products, sale orders, and sale order
lines in dependency order.

```mermaid
sequenceDiagram
    participant CLI
    participant Service as Sync Service
    participant ERP as ERP Reader
    participant UOW as Unit of Work
    participant DB as PostgreSQL
    CLI->>Service: SyncRequest
    Service->>UOW: create sync_run pending
    UOW->>DB: commit
    Service->>UOW: mark running
    loop entity pages
        Service->>ERP: fetch page by id and watermark
        loop records
            Service->>UOW: open per-record transaction
            UOW->>DB: insert/update/unchanged
            UOW->>DB: commit
        end
    end
    Service->>UOW: finalize counters and status
    UOW->>DB: commit
    Service-->>CLI: SyncResult
```

Full sync captures one UTC upper watermark at run start, uses no lower
watermark, and reads `write_date <= watermark_to`. It never deletes local rows
that are missing from Odoo.

Incremental sync uses the latest `completed` run with `failed_count = 0` as the
baseline. It reads `write_date > watermark_from` and
`write_date <= watermark_to`. Missing baseline creates a failed auditable run
instead of falling back to full sync.

Pagination is keyset-based on Odoo `id`. Mapping errors are represented as
per-record read outcomes so later records in the page can continue. Invalid,
unordered, missing, or duplicated source IDs remain fatal because safe cursor
progression is impossible.

Each successful record uses its own Unit of Work. Mapping and persistence
failures are logged to `sync_logs` in a separate transaction and processing
continues. If a sync log cannot be persisted, the run becomes fatal because
auditability is no longer guaranteed.

Counters reconcile as:

```text
fetched = inserted + updated + unchanged + failed
```

For graceful shutdown, the current record transaction finishes, no next record
or page starts, and the run is finalized as `cancelled`.

Structured logs are emitted as JSON by default. Sync logs and structured output
use sanitized error messages and bounded payload snapshots. Passwords, tokens,
authorization material, emails, and phone-like values are removed.

Current limitation: deletion synchronization is outside scope. Also, a clean
Odoo database includes two built-in contacts (`My Company`, `Administrator`),
so the live full sync processes 21 records total while the deterministic seed
dataset contributes 19 controlled records.
