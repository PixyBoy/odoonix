# syntax=docker/dockerfile:1

FROM python:3.12-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.11.26 /uv /uvx /usr/local/bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

RUN groupadd --system app && useradd --system --gid app --home-dir /app app

FROM base AS runtime-deps
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM base AS runtime
COPY --from=runtime-deps /app/.venv /app/.venv
COPY pyproject.toml uv.lock alembic.ini ./
COPY migrations ./migrations
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable && chown -R app:app /app
USER app
CMD ["alembic", "upgrade", "head"]

FROM base AS test-deps
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --all-groups --no-install-project

FROM base AS test
COPY --from=test-deps /app/.venv /app/.venv
COPY pyproject.toml uv.lock alembic.ini ./
COPY migrations ./migrations
COPY src ./src
COPY tests ./tests
RUN uv sync --frozen --all-groups --no-editable && chown -R app:app /app
USER app
CMD ["pytest", "-m", "unit or integration", "-v"]
