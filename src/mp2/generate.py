"""Stage 1: generate terms sheets, agreements and review pairs.

Records are written exactly as the model returned them, plus metadata the pipeline owns
(trace id, timestamp, template, fit level, style). Nothing is validated here: a record
that breaks the schema must reach the validation stage, so the validation rate and the
correction loop measure the generator rather than hide its failures.

Trace ids are derived from the run id and the plan, so an interrupted run resumes where
it stopped and never generates the same slot twice.
"""

from __future__ import annotations

import random
import time
import tomllib
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from string import Template
from typing import Any

from mp2.config import Config
from mp2.llm import CallResult, LLMSettings, RawObject, StructuredLLM
from mp2.plan import AgreementPlan, TermsSheetPlan, plan_agreements, plan_terms_sheets
from mp2.runs import append_jsonl, read_jsonl, sha256_file, write_json, write_jsonl

RISK_DESCRIPTIONS: dict[int, str] = {
    0: "minimal: negligence-based duties only, liability capped at the fee, mutual waivers",
    1: "balanced: negligence-based duties, liability capped at the insurance limits",
    2: "elevated: intermediate indemnity, liability cap above the insurance limits",
    3: "high: broad duty to defend, uncapped liability for some claims",
    4: "severe: broad-form indemnity, no liability cap, warranties of result",
}

FLAW_TEXT = {
    "implausible": (
        "- Somewhere in the clauses, include at least two commitments an engineering "
        "consultant could not credibly make or insure, for example a guarantee that "
        "construction will not exceed the estimate, a warranty that the design is fit for "
        "every purpose, a cited standard that does not exist, or most clauses marked "
        "\"absolute\"."
    ),
    "vague": (
        "- Draft the summary and several clauses in vague, boilerplate-heavy language: "
        "undefined \"best efforts\" and \"to the Client's sole satisfaction\" tests, stacked "
        "phrases such as \"including but not limited to\" and \"any and all\", and the same "
        "filler words repeated."
    ),
    "clean": "- Draft precisely, with commitments a design professional can insure.",
}

_SMALL_WORDS = {"of", "for", "and", "to", "the", "on", "in"}

CallFn = Callable[[list[dict[str, str]]], CallResult]


def clause_name(canonical: str) -> str:
    """limitation_of_liability -> Limitation of Liability."""
    words = canonical.split("_")
    return " ".join(
        w if (i and w in _SMALL_WORDS) else w.capitalize() for i, w in enumerate(words)
    )


def _names(clauses: list[str]) -> str:
    return "; ".join(clause_name(c) for c in clauses) if clauses else "none"


def load_styles(path: Path) -> dict[str, dict[str, str]]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def terms_sheet_prompt(template: str, plan: TermsSheetPlan) -> str:
    return Template(template).substitute(
        project_type=plan.project_type,
        discipline=plan.discipline,
        sector=plan.sector,
        owner_size=plan.owner_size.value,
        required_clauses=_names(plan.required_clauses),
        preferred_clauses=_names(plan.preferred_clauses),
        professional_liability_min_usd=plan.professional_liability_min_usd,
        general_liability_min_usd=plan.general_liability_min_usd,
        performance_period_months=plan.performance_period_months,
        risk_level=int(plan.risk_level),
        risk_description=RISK_DESCRIPTIONS[int(plan.risk_level)],
    )


def commencement_for(plan: AgreementPlan, seed: int) -> date:
    rng = random.Random(f"start:{seed}:{plan.terms_sheet_index}:{plan.index}")
    return date(2027, 1, 4) + timedelta(days=rng.randint(0, 180))


def _get(record: dict[str, Any], *keys: str, default: Any = "not stated") -> Any:
    value: Any = record
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def agreement_prompt(
    template: str,
    sheet_record: dict[str, Any],
    sheet: TermsSheetPlan,
    plan: AgreementPlan,
    styles: dict[str, dict[str, str]],
    commencement: date,
    reference_date: str = "2026-12-08",
) -> str:
    """The terms sheet as the model wrote it, with the plan's facts as the fallback."""
    style = styles[plan.drafting_style.value]
    flaws = []
    if plan.implausible_commitment:
        flaws.append(FLAW_TEXT["implausible"])
    if plan.vague_drafting:
        flaws.append(FLAW_TEXT["vague"])
    licensure = _get(sheet_record, "requirements", "licensure_required", default=[])
    return Template(template).substitute(
        style_name=style["name"],
        style_instructions=style["instructions"],
        owner_name=_get(sheet_record, "owner", "name"),
        owner_location=_get(sheet_record, "owner", "location"),
        project_title=_get(sheet_record, "project_title"),
        project_type=sheet.project_type,
        discipline=sheet.discipline,
        description=_get(sheet_record, "description"),
        required_clauses=_names(sheet.required_clauses),
        preferred_clauses=_names(sheet.preferred_clauses),
        professional_liability_min_usd=sheet.professional_liability_min_usd,
        general_liability_min_usd=sheet.general_liability_min_usd,
        performance_period_months=sheet.performance_period_months,
        licensure_required="; ".join(map(str, licensure)) if licensure else "not stated",
        include_clauses=_names(plan.include_clauses),
        professional_liability_usd=plan.professional_liability_usd,
        general_liability_usd=sheet.general_liability_min_usd,
        risk_level=int(plan.risk_level),
        risk_description=RISK_DESCRIPTIONS[int(plan.risk_level)],
        commencement_date=commencement.isoformat(),
        reference_date=reference_date,   # unused by agreement_v1
        flaw_instructions="\n".join(flaws) if flaws else FLAW_TEXT["clean"],
    )


def _record(result: CallResult, metadata: dict[str, Any]) -> dict[str, Any]:
    if result.parsed is not None:
        body = result.parsed.model_dump()
        body.pop("metadata", None)       # the pipeline owns metadata, not the model
    else:
        raw = result.attempts[-1].raw_response if result.attempts else None
        body = {"_unparsed_response": raw, "_error": result.error}
    body["metadata"] = metadata
    return body


def _call_log(trace_id: str, kind: str, result: CallResult) -> dict[str, Any]:
    return {
        "trace_id": trace_id,
        "kind": kind,
        "reported_model": result.reported_model,
        "latency_seconds": result.latency_seconds,
        "parsed": result.parsed is not None,
        "error": result.error,
        "attempts": [a.model_dump() for a in result.attempts],
    }


def make_caller(settings: LLMSettings) -> CallFn:
    llm = StructuredLLM(settings)
    return lambda messages: llm.call(RawObject, messages)


def generate(
    config: Config,
    run_id: str,
    *,
    sheets: int | None = None,
    per_sheet: tuple[int, int] | None = None,
    call: CallFn | None = None,
    progress: Callable[[str], None] = print,
) -> Path:
    run = config.run
    run_dir = run.runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    n_sheets = sheets or run.terms_sheets
    counts = per_sheet or run.agreements_per_sheet
    call = call or make_caller(config.generator)

    sheet_plans = plan_terms_sheets(n_sheets, run.seed)
    agreement_plans = plan_agreements(sheet_plans, counts, run.seed)
    ts_template = run.terms_sheet_prompt.read_text(encoding="utf-8")
    ag_template = run.agreement_prompt.read_text(encoding="utf-8")
    styles = load_styles(run.styles_path)

    write_json(run_dir / "run.json", {
        "run_id": run_id,
        "stage": "generate",
        "seed": run.seed,
        "terms_sheets": n_sheets,
        "agreements_per_sheet": list(counts),
        "planned_agreements": len(agreement_plans),
        "generator_model": config.generator.model,
        "generator_temperature": config.generator.temperature,
        "generator_mode": config.generator.mode,
        "prompts": {
            str(p).replace("\\", "/"): sha256_file(p)
            for p in (run.terms_sheet_prompt, run.agreement_prompt, run.styles_path)
        },
    })
    write_jsonl(run_dir / "plans_terms_sheets.jsonl", [p.to_dict() for p in sheet_plans])
    write_jsonl(run_dir / "plans_agreements.jsonl", [p.to_dict() for p in agreement_plans])

    ts_path = run_dir / "terms_sheets.jsonl"
    ag_path = run_dir / "agreements.jsonl"
    pair_path = run_dir / "pairs.jsonl"
    calls_path = run_dir / "calls.jsonl"
    done = {r["metadata"]["trace_id"] for r in read_jsonl(ts_path) + read_jsonl(ag_path)}
    sheet_records = {r["metadata"]["trace_id"]: r for r in read_jsonl(ts_path)}
    timings: dict[str, float] = {"terms_sheets": 0.0, "agreements": 0.0}

    started = time.monotonic()
    for plan in sheet_plans:
        trace_id = f"{run_id}-ts{plan.index:03d}"
        if trace_id in done:
            continue
        prompt = terms_sheet_prompt(ts_template, plan)
        result = call([{"role": "user", "content": prompt}])
        record = _record(result, {
            "trace_id": trace_id,
            "generated_at": datetime.now(UTC).isoformat(),
            "prompt_template": run.terms_sheet_prompt.stem,
            "is_niche_project": plan.is_niche_project,
        })
        append_jsonl(ts_path, record)
        append_jsonl(calls_path, _call_log(trace_id, "terms_sheet", result))
        sheet_records[trace_id] = record
        progress(f"terms sheet {plan.index + 1}/{len(sheet_plans)} "
                 f"{'ok' if result.parsed is not None else 'unparsed'} "
                 f"{result.latency_seconds:.1f}s")
    timings["terms_sheets"] = round(time.monotonic() - started, 1)

    started = time.monotonic()
    for k, plan in enumerate(agreement_plans, start=1):
        sheet = sheet_plans[plan.terms_sheet_index]
        sheet_id = f"{run_id}-ts{sheet.index:03d}"
        trace_id = f"{run_id}-ag{sheet.index:03d}-{plan.index:02d}"
        if trace_id in done:
            continue
        commencement = commencement_for(plan, run.seed)
        prompt = agreement_prompt(
            ag_template, sheet_records.get(sheet_id, {}), sheet, plan, styles, commencement,
            run.reference_date,
        )
        result = call([{"role": "user", "content": prompt}])
        record = _record(result, {
            "trace_id": trace_id,
            "generated_at": datetime.now(UTC).isoformat(),
            "prompt_template": run.agreement_prompt.stem,
            "terms_sheet_trace_id": sheet_id,
            "fit_level": plan.fit_level.value,
            "drafting_style": plan.drafting_style.value,
        })
        append_jsonl(ag_path, record)
        append_jsonl(pair_path, {
            "pair_id": f"{run_id}-pr{sheet.index:03d}-{plan.index:02d}",
            "terms_sheet_trace_id": sheet_id,
            "agreement_trace_id": trace_id,
            "fit_level": plan.fit_level.value,
            "drafting_style": plan.drafting_style.value,
            "is_niche_project": sheet.is_niche_project,
            "created_at": datetime.now(UTC).isoformat(),
        })
        append_jsonl(calls_path, _call_log(trace_id, "agreement", result))
        progress(f"agreement {k}/{len(agreement_plans)} {plan.fit_level.value} "
                 f"{plan.drafting_style.value} "
                 f"{'ok' if result.parsed is not None else 'unparsed'} "
                 f"{result.latency_seconds:.1f}s")
    timings["agreements"] = round(time.monotonic() - started, 1)
    write_json(run_dir / "timing_generate.json", timings)
    return run_dir
