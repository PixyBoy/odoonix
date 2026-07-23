# Synchronization

Start the stack and run the automatic full sync:

```bash
docker compose up --build
```

Manual full sync:

```bash
docker compose run --rm sync python -m odoo_sync sync --full
```

Manual incremental sync:

```bash
docker compose run --rm sync python -m odoo_sync sync --incremental
```

JSON output:

```bash
docker compose run --rm sync python -m odoo_sync sync --full --output json
docker compose run --rm sync python -m odoo_sync status --output json
```

Status by run ID:

```bash
docker compose run --rm sync python -m odoo_sync status --run-id 1
```

Exit codes:

- `0`: completed
- `2`: completed with record errors
- `1`: fatal failure
- `64`: invalid command or configuration
- `75`: another sync is already running
- `130`: cancelled by SIGINT or SIGTERM

Inspect logs:

```bash
docker compose logs sync
```

Inspect sync runs:

```bash
docker compose exec sync-db psql -U sync -d odoonix_sync \
  -c "select * from sync_runs order by id desc;"
```

Inspect sync logs:

```bash
docker compose exec sync-db psql -U sync -d odoonix_sync \
  -c "select id, sync_run_id, entity_type, odoo_id, operation, error_type from sync_logs order by id;"
```

`completed_with_errors` means individual records failed but the sync completed all pages
it could safely process. Check `sync_logs` for the affected records.

If incremental sync reports no baseline, run a successful full sync first. Only
completed runs with zero failed records become incremental baselines.

Safe reruns are expected. Existing rows are compared field by field; unchanged records
are not updated and duplicate rows are prevented by Odoo ID constraints.
