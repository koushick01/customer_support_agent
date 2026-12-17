FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
COPY shared ./shared
COPY server ./server
COPY agent/pyproject.toml ./agent/pyproject.toml
RUN uv sync --frozen --no-dev --package server
ENV PATH="/app/.venv/bin:$PATH"
WORKDIR /app/server
EXPOSE 8000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips=*"]
