"""Stage 6: the review API.

    POST /review-contract          review one agreement against one terms sheet
    GET  /health                   service status
    GET  /analysis/failure-rates   aggregate statistics from the latest labeled run

Run: MP2_RUN_DIR=runs/<run-id> uv run uvicorn mp2.api:app --port 8092
The judge is used only when a request sets "use_judge": true and MP2_CONFIG names a
config file with a [judge] section. Settings, logging and deployment: docs/deploy.md.
"""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from mp2 import logs, tracing
from mp2.label_stage import latest
from mp2.labels import label_pair, load_thresholds
from mp2.runs import read_json
from mp2.schemas import Agreement, TermsSheet
from mp2.settings import ServiceSettings, SettingsError, load_settings
from mp2.validation import validate_record

try:
    VERSION = version("mp2-contracts")
except PackageNotFoundError:  # running from a source tree that was not installed
    VERSION = "0.1.0"

THRESHOLDS = load_thresholds(load_settings().thresholds)
REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
log = logs.configure()

RECOMMENDATIONS = {
    "low_overlap": "Add the clauses the terms sheet asks for; the draft covers too few of them.",
    "insurance_shortfall": "Raise the professional liability limit to the required minimum, "
                           "or agree a lower minimum with the owner in writing.",
    "risk_mismatch": "Bring the indemnity and liability-cap wording to the risk level the "
                     "owner set; the draft is more than one level away.",
    "missing_core_clauses": "Add the owner's three priority clauses; at least one is absent.",
    "implausible_commitment": "Remove guarantees and absolute obligations a design professional "
                              "cannot insure, and check every date and cited standard.",
    "vague_language": "Replace undefined efforts and satisfaction tests and stacked boilerplate "
                      "with specific, measurable terms.",
}


class ReviewRequest(BaseModel):
    terms_sheet: dict[str, Any]
    agreement: dict[str, Any]
    use_judge: bool = False


class ReviewResponse(BaseModel):
    clause_overlap: float
    insurance_ratio: float
    risk_gap: int
    flags: dict[str, bool]
    failure_count: int
    evidence: dict[str, Any]
    recommendations: list[str]
    judge: dict[str, Any] | None = None
    judge_error: str | None = None
    timing_ms: dict[str, float] = Field(default_factory=dict)


def _with_metadata(raw: dict[str, Any], kind: str) -> dict[str, Any]:
    """API callers send documents, not pipeline records: fill the metadata the schema needs."""
    record = dict(raw)
    meta = dict(record.get("metadata") or {})
    if kind == "terms_sheet":
        meta.setdefault("trace_id", "api-terms-sheet")
        meta.setdefault("is_niche_project", False)
    else:
        meta.setdefault("trace_id", "api-agreement")
        meta.setdefault("prompt_template", "api")
        meta.setdefault("terms_sheet_trace_id", "api-terms-sheet")
    record["metadata"] = meta
    return record


def _judge(settings: ServiceSettings) -> Any:
    if settings.config is None:
        return None
    from mp2.config import load_config
    from mp2.judge import Judge

    config = load_config(settings.config)
    if not config.judge:
        return None
    if settings.judge_prompt:  # default prompts/judge_v2.md
        return Judge(config.judge, prompt=settings.judge_prompt)
    return Judge(config.judge)


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    # A bad setting stops the service here, before it accepts a request.
    settings = load_settings()
    logs.configure(settings.log_level, settings.log_format)
    tracing.configure(release=VERSION)
    log.info(f"service started: version {VERSION}, thresholds {settings.thresholds}, "
             f"statistics run {settings.run_dir or 'none'}, "
             f"judge configured: {settings.judge_configured}, "
             f"tracing: {tracing.client() is not None}")
    try:
        yield
    finally:
        tracing.shutdown()  # sends any traces still buffered


app = FastAPI(title="MP2 contract review", version=VERSION, lifespan=_lifespan)
app.state.judge = None
app.state.judge_loaded = False


@app.middleware("http")
async def _request_log(request: Request, call_next: Any) -> Any:
    """Give every request an id, log one line for it, and turn a crash into a JSON 500."""
    supplied = request.headers.get("x-request-id", "")
    request_id = supplied if REQUEST_ID.fullmatch(supplied) else uuid.uuid4().hex
    request.state.request_id = request_id
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:  # the line below is the only place a crash is reported
        log.exception("request failed", extra={
            "request_id": request_id, "method": request.method, "path": request.url.path,
            "status": 500, "error": type(exc).__name__,
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2)})
        response = JSONResponse(status_code=500, content={
            "error": "internal_error", "request_id": request_id})
    else:
        log.info("request", extra={
            "request_id": request_id, "method": request.method, "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            **({"trace_id": request.state.trace_id}
               if getattr(request.state, "trace_id", None) else {})})
    response.headers["X-Request-ID"] = request_id
    if getattr(request.state, "trace_id", None):
        response.headers["X-Trace-ID"] = request.state.trace_id
    return response


@app.exception_handler(SettingsError)
async def _settings_error(request: Request, exc: SettingsError) -> JSONResponse:
    # A setting changed after start-up and no longer points at a real file or folder.
    return JSONResponse(status_code=500, content={
        "error": "configuration_error", "detail": str(exc),
        "request_id": getattr(request.state, "request_id", None)})


@app.exception_handler(RequestValidationError)
async def _request_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # malformed JSON or a body that is not {terms_sheet, agreement}
    return JSONResponse(status_code=422, content={
        "error": "invalid_request",
        "detail": [{"loc": list(e.get("loc", ())), "msg": e.get("msg"), "type": e.get("type")}
                   for e in exc.errors()],
    })


@app.get("/health")
def health() -> dict[str, Any]:
    settings = load_settings()
    return {"status": "ok", "version": VERSION,
            "stats_run": settings.run_dir.name if settings.run_dir else None,
            "judge_configured": settings.judge_configured}


@app.get("/analysis/failure-rates")
def failure_rates() -> JSONResponse:
    run_dir = load_settings().run_dir
    try:
        stats = read_json(latest(run_dir, "failure_stats")) if run_dir else None
    except FileNotFoundError:
        stats = None
    if stats is None:
        return JSONResponse(status_code=404, content={
            "error": "no_statistics", "detail": "set MP2_RUN_DIR to a labeled run"})
    keys = ("run_id", "pairs", "rates_overall", "rates_by_fit_level", "rates_by_drafting_style",
            "rates_by_niche", "rates_by_agreement_risk_level", "mean_overlap_by_fit")
    return JSONResponse(content={k: stats.get(k) for k in keys})


_VERDICT_FLAGS = ("has_implausible_commitments", "has_vague_language", "overall_quality_score")


def _usage(result: Any) -> dict[str, int]:
    """Token counts over every attempt the judge made, when the server reported them."""
    usage: dict[str, int] = {}
    for key, field in (("input", "prompt_tokens"), ("output", "completion_tokens")):
        counts = [getattr(a, field) for a in result.attempts if getattr(a, field) is not None]
        if counts:
            usage[key] = sum(counts)
    return usage


@app.post("/review-contract", response_model=ReviewResponse)
def review_contract(request: ReviewRequest, http: Request) -> Any:
    content = tracing.content_by_env()
    request_id = getattr(http.state, "request_id", "none")
    with tracing.trace("review-contract", request_id=request_id, tags=["mp2", "review"],
                       metadata={"use_judge": request.use_judge}) as (top, trace_id):
        if trace_id:
            http.state.trace_id = trace_id
        if content:
            top.update(input=request.model_dump())
        response = _review(request, content)
        if isinstance(response, JSONResponse):
            top.update(level="WARNING", status_message="schema validation failed",
                       output={"status": response.status_code})
        else:
            top.update(output={"flags": response.flags,
                               "failure_count": response.failure_count,
                               "judge_error": response.judge_error,
                               "timing_ms": response.timing_ms})
        return response


def _review(request: ReviewRequest, content: bool) -> Any:
    t0 = time.perf_counter()
    outcomes = {kind: validate_record(_with_metadata(raw, kind), kind) for kind, raw in
                (("terms_sheet", request.terms_sheet), ("agreement", request.agreement))}
    invalid = {kind: o for kind, o in outcomes.items() if not o.valid}
    if invalid:
        return JSONResponse(status_code=422, content={
            "error": "schema_validation_failed",
            "detail": {kind: [{"field": e.field_path, "category": e.category.value,
                               "type": e.error_type, "message": e.message}
                              for e in o.errors] for kind, o in invalid.items()},
        })
    sheet: TermsSheet = outcomes["terms_sheet"].model
    agreement: Agreement = outcomes["agreement"].model
    pair = {"pair_id": "api", "terms_sheet_trace_id": sheet.metadata.trace_id,
            "agreement_trace_id": agreement.metadata.trace_id, "fit_level": None,
            "drafting_style": None, "is_niche_project": sheet.metadata.is_niche_project}
    with tracing.span("rules", metadata={"thresholds": str(load_settings().thresholds)}) as rules:
        labels = label_pair(sheet, agreement, pair, THRESHOLDS)
        rules.update(output={"flags": labels.flags, "clause_overlap": labels.clause_overlap,
                             "insurance_ratio": labels.insurance_ratio,
                             "risk_gap": labels.risk_gap})
    t1 = time.perf_counter()

    judge_out, judge_error = None, None
    if request.use_judge:
        if not app.state.judge_loaded:
            app.state.judge = _judge(load_settings())
            app.state.judge_loaded = True
        if app.state.judge is None:
            judge_error = "judge not configured (set MP2_CONFIG to a config with [judge])"
        else:
            judge = app.state.judge
            llm = judge.llm.settings
            with tracing.generation(
                    "judge", model=llm.model,
                    model_parameters={"temperature": llm.temperature,
                                      "max_tokens": llm.max_tokens, "mode": llm.mode},
                    metadata={"prompt": judge.prompt_name}) as gen:
                result = judge.review(sheet, agreement)
                if result.parsed is not None:
                    judge_out = result.parsed.model_dump()
                else:
                    judge_error = result.error or "the judge returned no valid verdict"
                verdict = (judge_out if content or judge_out is None else
                           {k: judge_out[k] for k in _VERDICT_FLAGS})
                gen.update(output=verdict if judge_out else {"error": judge_error},
                           usage_details=_usage(result) or None,
                           metadata={"attempts": len(result.attempts),
                                     "reported_model": result.reported_model},
                           **({"level": "ERROR", "status_message": judge_error}
                              if judge_error else {}))
    t2 = time.perf_counter()

    return ReviewResponse(
        clause_overlap=labels.clause_overlap,
        insurance_ratio=labels.insurance_ratio,
        risk_gap=labels.risk_gap,
        flags=labels.flags,
        failure_count=sum(labels.flags.values()),
        evidence=labels.evidence,
        recommendations=[RECOMMENDATIONS[f] for f, v in labels.flags.items() if v],
        judge=judge_out,
        judge_error=judge_error,
        timing_ms={"rules": round((t1 - t0) * 1000, 2), "judge": round((t2 - t1) * 1000, 2)},
    )
