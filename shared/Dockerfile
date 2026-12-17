# One-shot job: run DB migrations (and optionally seed demo data)
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY shared ./shared
COPY agent/pyproject.toml ./agent/pyproject.toml
COPY server/pyproject.toml ./server/pyproject.toml
RUN uv sync --frozen --no-dev --package shared
ENV PATH="/app/.venv/bin:$PATH"
WORKDIR /app/shared/src/shared
CMD ["alembic", "upgrade", "head"]
