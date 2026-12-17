FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
COPY shared ./shared
COPY agent ./agent
COPY server/pyproject.toml ./server/pyproject.toml
RUN uv sync --frozen --no-dev --package agent
ENV PATH="/app/.venv/bin:$PATH"
WORKDIR /app/agent
# Pre-download silero / turn-detector / noise-cancellation model files
# Placeholder only so imports succeed at build time; nothing connects to it
RUN DATABASE_URL=postgresql://build:build@localhost:5432/build python main.py download-files
CMD ["./start.sh", "start"]
