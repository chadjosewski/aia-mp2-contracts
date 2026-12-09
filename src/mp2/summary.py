"""The pipeline summary: one JSON file with a run's totals, rates and stage timings.

Collected from the stage outputs already in the run directory, so it reports what the
stages recorded rather than recomputing anything.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mp2.label_stage import latest
from mp2.runs import read_json, read_jsonl, utc_stamp, write_json


def _maybe(run: Path, prefix: str) -> dict[str, Any] | None:
    try:
        return read_json(latest(run, prefix))
    except FileNotFoundError:
        return None


def pipeline_summary(run: Path) -> dict[str, Any]:
    generate_run = read_json(run / "run.json")
    timing = read_json(run / "timing_generate.json") if (run / "timing_generate.json").exists() \
        else {}
    schema = read_json(latest(run, "schema_failure_modes"))
    stats = read_json(latest(run, "failure_stats"))
    correction = _maybe(run, "correction_stats")
    api = read_json(run / "api_timing.json") if (run / "api_timing.json").exists() else None
    reused = run / "reused_terms_sheets.json"
    summary = {
        "run_id": run.name,
        "stamp": utc_stamp(),
        "generator_model": generate_run["generator_model"],
        "prompts": generate_run["prompts"],
        "terms_sheets_reused_from": read_json(reused)["source_run"] if reused.exists() else None,
        "records": {
            "terms_sheets": len(read_jsonl(run / "terms_sheets.jsonl")),
            "agreements": len(read_jsonl(run / "agreements.jsonl")),
            "pairs": len(read_jsonl(run / "pairs.jsonl")),
            "pairs_labeled": stats["pairs"],
        },
        "validation": {
            "rate": schema["overall"]["validation_rate"],
            "target": 0.9,
            "by_kind": {k: v["validation_rate"] for k, v in schema["by_kind"].items()},
            "errors_by_category": schema["overall"]["errors_by_category"],
        },
        "failure_distribution": {
            "thresholds": stats["thresholds"],
            "rates_overall": stats["rates_overall"],
            "mean_overlap_by_fit": stats["mean_overlap_by_fit"],
        },
        "correction": None if correction is None else {
            k: correction[k] for k in ("invalid_records", "corrected", "correction_rate",
                                       "target", "mean_attempts_per_success", "by_attempt")
        },
        "api": None if api is None else {k: v for k, v in api.items() if k != "edge_cases"} | {
            "edge_cases_handled": sum(e["handled"] for e in api["edge_cases"]),
            "edge_cases": len(api["edge_cases"]),
        },
        "seconds_by_stage": {
            "generate_terms_sheets": timing.get("terms_sheets"),
            "generate_agreements": timing.get("agreements"),
            "validate": schema.get("seconds"),
            "label": stats.get("seconds"),
            "correct": None if correction is None else correction.get("seconds"),
        },
    }
    write_json(run / f"pipeline_summary_{summary['stamp']}.json", summary)
    return summary
