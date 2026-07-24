# Acceptance Evidence

This file records stable summarized evidence only. It intentionally does not contain
local paths, container IDs, passwords, raw logs, or environment dumps.

## Repository

| Item              | Evidence                                                    |
| ----------------- | ----------------------------------------------------------- |
| Repository remote | `origin` points to `https://github.com/PixyBoy/odoonix.git` |
| Base branch       | `17.0`                                                      |
| Head branch       | `feature/odoo-backend-sync`                                 |
| Base relationship | `origin/17.0` is an ancestor of the current head            |

## Fast Preconditions Executed

| Command                                                                                                                                         | Exit code | Result                                                                                  |
| ----------------------------------------------------------------------------------------------------------------------------------------------- | --------: | --------------------------------------------------------------------------------------- |
| `uv run ruff format --check .` from `sync_backend`                                                                                              |         0 | 124 files already formatted                                                             |
| `uv run ruff check .` from `sync_backend`                                                                                                       |         0 | all checks passed                                                                       |
| `uv run mypy src tests` from `sync_backend`                                                                                                     |         0 | no issues in 121 source files                                                           |
| `uv run pytest -m unit` from `sync_backend`                                                                                                     |         0 | 123 passed, 59 deselected, including documentation integrity                            |
| `uv run pytest tests/integration/database tests/integration/sync -v` from `sync_backend`, with `SYNC_DB_HOST=127.0.0.1` and `SYNC_DB_PORT=5434` |         0 | 35 passed                                                                               |
| `uv run pytest -m end_to_end -v` from `sync_backend`, with host-port Odoo and sync database settings                                            |         0 | 1 passed, 181 deselected                                                                |
| `docker compose config --quiet`                                                                                                                 |         0 | Compose configuration valid                                                             |
| `uv run pip-audit`                                                                                                                              |         0 | no known vulnerabilities found; local project package skipped because it is not on PyPI |
| `.\\.venv\\Scripts\\pre-commit.exe run --all-files --show-diff-on-failure`                                                                      |         0 | all hooks passed                                                                        |
| local secret-pattern scan over tracked files                                                                                                    |         0 | no findings                                                                             |
| `uv run pytest -m performance --collect-only -q` from `sync_backend`                                                                            |         1 | no tests collected; this is a coverage gap, not a pass                                  |
| `uv run pytest -m e2e --collect-only -q` from `sync_backend`                                                                                    |         1 | no tests collected; this is a marker gap, not a pass                                    |

## Execution Notes

On this Windows host, database connections using `SYNC_DB_HOST=localhost` hung against
the Docker-published PostgreSQL port. The same tests passed with
`SYNC_DB_HOST=127.0.0.1`.

## Known Missing Acceptance Evidence

Task 008 is not complete until these are run and recorded on the final commit:

- clean-room Compose acceptance project `odoonix_acceptance`
- deterministic Odoo seed counts from the clean-room run
- first full-sync counters from the clean-room run
- second full-sync idempotency counters from the clean-room run
- incremental-sync counters from the clean-room run
- concurrent-lock acceptance scenario
- stale-run reconciliation acceptance scenario
- graceful-cancellation acceptance scenario
- implemented performance tests
- implemented `e2e` marker tests
- migration downgrade/upgrade/drift gate
- required line coverage and branch coverage thresholds
- final pushed commit SHA
- pull request URL and CI result

## Current Coverage Reality

The current unit-only coverage report is not an acceptance coverage result. It is lower
than the Task 008 required project threshold because it intentionally excludes
integration and E2E coverage. Do not use it as final acceptance evidence.
