FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_LINK_MODE=copy UV_NO_CACHE=1 PYTHONUNBUFFERED=1

# /data holds the SQLite volume; /app must be writable for Gradio's tunnel certificate
RUN useradd --create-home app && mkdir /data && chown app /data /app

COPY --chown=app pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY --chown=app backend/expenses backend/expenses
RUN uv sync --locked --no-dev

USER app
ENV PATH="/app/.venv/bin:$PATH" DATABASE_PATH=/data/expenses.db HOST=0.0.0.0
CMD ["start"]
