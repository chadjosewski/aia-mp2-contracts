# Running the review API

The review API (stage 6) checks one engineering agreement against one terms sheet with
the rule-based labels, and optionally with the LLM judge. This page covers its settings,
the container, logs and what it does not protect.

## Run it

From a checkout, with nothing set:

```
uv sync --extra api
uv run uvicorn mp2.api:app --port 8092
```

As a container, with the published `run-002` statistics built in:

```
docker build -t mp2-review .
docker run --rm -p 127.0.0.1:8092:8092 mp2-review
curl http://127.0.0.1:8092/health
```

The image runs as an unprivileged user (`app`, uid 10001), has a health check on
`GET /health`, and holds no contract records: only the rule thresholds, the judge prompt
and the run-002 failure statistics.

## Settings

All settings are environment variables. Each has a default that works from a checkout.
A setting that names a missing file or folder stops the service at start-up, and the
error names the variable.

| Variable | Default | What it sets |
| --- | --- | --- |
| `MP2_THRESHOLDS` | `config/labels_v3.toml` | The rule thresholds the labels use |
| `MP2_RUN_DIR` | none (in the image: `/app/stats/run-002`) | The labeled run whose `failure_stats_*.json` serves `GET /analysis/failure-rates` |
| `MP2_CONFIG` | none | A config file with a `[judge]` section; without it, `use_judge` requests get a `judge_error` |
| `MP2_JUDGE_PROMPT` | `prompts/judge_v2.md` | The judge prompt |
| `MP2_API_KEY` | none | The key for the judge's model server, if it needs one (the name is set by `api_key_env` in the config) |
| `MP2_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `MP2_LOG_FORMAT` | `json` | `json` (one object per line) or `text` |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | none | Turn on Langfuse tracing (both needed); see [Tracing](#tracing) |
| `LANGFUSE_BASE_URL` | `https://cloud.langfuse.com` | The Langfuse server; set it for a self-hosted one |
| `MP2_TRACING` | on when the keys are set | `off` turns tracing off with the keys still set |
| `MP2_TRACE_CONTENT` | off | `1` also sends the terms sheet, the agreement and the judge's full verdict |

### The judge in a container

The judge calls an OpenAI-compatible server. Mount a config and point its `base_url` at a
server the container can reach; on Docker Desktop a server on the host is
`http://host.docker.internal:8080/v1`:

```
docker run --rm -p 127.0.0.1:8092:8092 \
  -v "$PWD/config.toml:/app/config.toml:ro" -e MP2_CONFIG=/app/config.toml \
  mp2-review
```

The rules-only path needs no model. The judge adds about 4 seconds per review on the
reported local model (median, `results/run-002/api_timing.json`).

## Health

`GET /health` answers `{"status": "ok", "version": ..., "stats_run": ..., "judge_configured": ...}`.
It does not call the judge's model server, so a slow or stopped model does not fail the
health check; a review that asks for the judge then reports the problem in `judge_error`.

## Tracing

With `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` set, each review is one trace in
[Langfuse](https://langfuse.com):

```
review-contract          span: request id, use_judge, the flags, failure count and timings
├── rules                span: the six flags, clause overlap, insurance ratio, risk gap
└── judge                generation: model, temperature, max_tokens, prompt version,
                         input and output tokens, latency; level ERROR when it fails
```

The response carries the trace id in an `X-Trace-ID` header, and the request's log line
carries it as `trace_id`, so a log line leads to its trace and back. Without the keys the
service never imports the Langfuse SDK and sends nothing.

**What leaves the service.** By default no contract text does: the trace has no input,
and its outputs are the flags, scores and timings. The judge's output is reduced to its
two booleans and its quality score; its written details stay out. `MP2_TRACE_CONTENT=1`
sends the full terms sheet, agreement and verdict, which belongs only on a Langfuse you
host yourself. Langfuse's own self-hosting guide is at
<https://langfuse.com/self-hosting>.

```
docker run --rm -p 127.0.0.1:8092:8092 \
  -e LANGFUSE_PUBLIC_KEY -e LANGFUSE_SECRET_KEY -e LANGFUSE_BASE_URL \
  mp2-review
```

Spans are sent in the background in batches and flushed when the service shuts down. A
Langfuse server that is down or slow does not fail a review.

## Logs

The service writes one line per request to standard output, as JSON by default:

```json
{"time": "2026-12-29T22:10:04.512+00:00", "level": "INFO", "logger": "mp2.api", "message": "request", "request_id": "3f1c…", "trace_id": "fe55…", "method": "POST", "path": "/review-contract", "status": 200, "duration_ms": 3.4}
```

- **No contract text.** A log line never holds a request or response body: no terms sheet,
  agreement, clause or judge verdict.
- **Request ids.** Every response carries an `X-Request-ID` header. A caller's own id is
  kept if it is 1–64 letters, digits, `.`, `_` or `-`; otherwise the service makes one.
- **Errors.** An unexpected error is logged with its exception and answered with
  `{"error": "internal_error", "request_id": ...}` and status 500, without the exception
  text.

## What it does not protect

- **No authentication and no TLS.** Bind it to localhost, as the commands above do, or put
  it behind a gateway that authenticates callers and terminates TLS.
- **No rate limit or request size limit** beyond what the gateway or server in front of it
  sets.
- **Synthetic data only.** The rules and the judge were built and measured on synthetic
  agreements. They are not a substitute for review by a qualified person.

## Continuous integration

`.github/workflows/ci.yml` runs on every push to `submission` and every pull request:
`ruff check`, the test suite (offline: no model server and no API key), then a container
build and a smoke test of `/health` and `/analysis/failure-rates` against the built image.
The workflow's actions are pinned to full commit hashes.
