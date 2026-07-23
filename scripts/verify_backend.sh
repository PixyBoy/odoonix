#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "${script_dir}/.." && pwd)"
backend_dir="${repo_root}/sync_backend"

require_tool() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "missing required tool: $1" >&2
    exit 127
  fi
}

stage() {
  echo
  echo "==> $1"
}

require_tool docker
require_tool uv

cd "${repo_root}"

stage "Compose config"
docker compose config --quiet

cd "${backend_dir}"

stage "Frozen dependencies"
uv sync --frozen --all-groups

stage "Ruff format"
uv run ruff format --check .

stage "Ruff lint"
uv run ruff check .

stage "Mypy"
uv run mypy src tests

stage "Unit tests"
uv run pytest -m unit

stage "Integration tests"
uv run pytest -m integration

stage "Coverage XML"
uv run pytest --cov=odoo_sync --cov-branch --cov-report=term-missing --cov-report=xml

stage "Dependency audit"
if uv run pip-audit --version >/dev/null 2>&1; then
  uv run pip-audit
else
  echo "pip-audit is not installed in this environment" >&2
  exit 127
fi

echo
echo "backend verification passed"
