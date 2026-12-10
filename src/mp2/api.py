"""Stage 6: the review API.

    POST /review-contract          review one agreement against one terms sheet
    GET  /health                   service status
    GET  /analysis/failure-rates   aggregate statistics from the latest labeled run

Run: MP2_RUN_DIR=runs/<run-id> uv run uvicorn mp2.api:app --port 8092
The judge is used only when a request sets "use_judge": true and MP2_CONFIG names a
config file with a [judge] section.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from mp2.label_stage import latest
from mp2.labels import label_pair, load_thresholds
from mp2.runs import read_json
from mp2.schemas import Agreement, TermsSheet
from mp2.validation import validate_record

THRESHOLDS = load_thresholds(Path(os.environ.get("MP2_THRESHOLDS", "config/labels_v3.toml")))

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


def _judge() -> Any:
    config_path = os.environ.get("MP2_CONFIG")
    if not config_path:
        return None
    from mp2.config import load_config
    from mp2.judge import Judge

    config = load_config(Path(config_path))
    if not config.judge:
        return None
    prompt = os.environ.get("MP2_JUDGE_PROMPT")  # default prompts/judge_v2.md
    return Judge(config.judge, prompt=Path(prompt)) if prompt else Judge(config.judge)


app = FastAPI(title="MP2 contract review", version="0.1.0")
app.state.judge = None
app.state.judge_loaded = False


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
    run_dir = os.environ.get("MP2_RUN_DIR")
    return {"status": "ok", "stats_run": Path(run_dir).name if run_dir else None,
            "judge_configured": bool(os.environ.get("MP2_CONFIG"))}


@app.get("/analysis/failure-rates")
def failure_rates() -> JSONResponse:
    run_dir = os.environ.get("MP2_RUN_DIR")
    try:
        stats = read_json(latest(Path(run_dir), "failure_stats")) if run_dir else None
    except FileNotFoundError:
        stats = None
    if stats is None:
        return JSONResponse(status_code=404, content={
            "error": "no_statistics", "detail": "set MP2_RUN_DIR to a labeled run"})
    keys = ("run_id", "pairs", "rates_overall", "rates_by_fit_level", "rates_by_drafting_style",
            "rates_by_niche", "rates_by_agreement_risk_level", "mean_overlap_by_fit")
    return JSONResponse(content={k: stats.get(k) for k in keys})


@app.post("/review-contract", response_model=ReviewResponse)
def review_contract(request: ReviewRequest) -> Any:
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
    labels = label_pair(sheet, agreement, pair, THRESHOLDS)
    t1 = time.perf_counter()

    judge_out, judge_error = None, None
    if request.use_judge:
        if not app.state.judge_loaded:
            app.state.judge = _judge()
            app.state.judge_loaded = True
        if app.state.judge is None:
            judge_error = "judge not configured (set MP2_CONFIG to a config with [judge])"
        else:
            result = app.state.judge.review(sheet, agreement)
            if result.parsed is not None:
                judge_out = result.parsed.model_dump()
            else:
                judge_error = result.error or "the judge returned no valid verdict"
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
