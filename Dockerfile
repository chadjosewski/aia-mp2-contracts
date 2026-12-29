# The review API (stage 6) as a container. Rules-only review works with no model;
# the optional LLM judge needs MP2_CONFIG pointing at a mounted config with a [judge]
# section and an OpenAI-compatible server the container can reach. See docs/deploy.md.

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first, so a code change does not reinstall them.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --extra api --extra tracing --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --extra api --extra tracing --no-editable

FROM python:3.12-slim
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
# The rule thresholds and judge prompt the service reads, and the published run-002
# statistics for GET /analysis/failure-rates. No contract records are copied in.
COPY config/labels_v3.toml config/labels_v3.toml
COPY prompts/judge_v2.md prompts/judge_v2.md
COPY results/run-002/failure_stats_*.json stats/run-002/
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    MP2_RUN_DIR=/app/stats/run-002 \
    MP2_LOG_FORMAT=json
USER app
EXPOSE 8092
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8092/health', timeout=3)"]
# The service logs one JSON line per request itself, so uvicorn's access log is off.
CMD ["uvicorn", "mp2.api:app", "--host", "0.0.0.0", "--port", "8092", "--no-access-log"]
