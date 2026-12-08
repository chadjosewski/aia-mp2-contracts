"""Stage 5 (correction loop): send each invalid record back with its errors, up to 3 times.

Each attempt gives the model the categorized Pydantic errors (field path, error type,
message, invalid value) and the current version of the record, then validates the answer
with the same schema. A record that validates is corrected; one still invalid after the
last attempt is marked permanently failed. Every attempt is recorded, so the statistics
show whether the loop fixes records or only moves their errors around.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from string import Template
from typing import Any

from mp2.label_stage import latest
from mp2.llm import CallResult
from mp2.runs import read_jsonl, sha256_file, utc_stamp, write_json, write_jsonl
from mp2.validation import FieldError, validate_record

CallFn = Callable[[list[dict[str, str]]], CallResult]


def _error_lines(errors: list[dict[str, Any]] | list[FieldError]) -> str:
    lines = []
    for e in errors:
        d = e if isinstance(e, dict) else {
            "category": e.category.value, "field_path": e.field_path,
            "error_type": e.error_type, "message": e.message, "invalid_value": e.invalid_value,
        }
        value = json.dumps(d.get("invalid_value"), default=str)
        if len(value) > 200:
            value = value[:200] + "..."
        lines.append(f"- {d['field_path'] or '(record)'}: {d['category']} ({d['error_type']}): "
                     f"{d['message']}. Invalid value: {value}")
    return "\n".join(lines)


def _body(record: dict[str, Any] | None) -> dict[str, Any]:
    return {k: v for k, v in (record or {}).items() if k != "metadata"}


def correct_record(
    item: dict[str, Any], template: str, call: CallFn, max_attempts: int = 3
) -> dict[str, Any]:
    kind = item["kind"]
    record = item.get("record") or {}
    metadata = record.get("metadata", {})
    current = _body(record)
    errors: list[Any] = item["errors"]
    history: list[dict[str, Any]] = []
    for attempt in range(1, max_attempts + 1):
        prompt = Template(template).substitute(
            kind=kind.replace("_", " "),
            errors=_error_lines(errors),
            record=json.dumps(current, indent=2, ensure_ascii=False, default=str),
        )
        result = call([{"role": "user", "content": prompt}])
        if result.parsed is None:
            history.append({"attempt": attempt, "valid": False, "error": result.error or
                            "no JSON object in the response", "categories": []})
            continue
        candidate = _body(result.parsed.model_dump())
        outcome = validate_record(candidate | {"metadata": metadata}, kind)
        history.append({
            "attempt": attempt,
            "valid": outcome.valid,
            "categories": [e.category.value for e in outcome.errors],
            "fields": [e.field_path for e in outcome.errors],
            "latency_seconds": result.latency_seconds,
        })
        if outcome.valid:
            return {"record_id": item["record_id"], "kind": kind, "corrected": True,
                    "attempts": attempt, "history": history,
                    "record": outcome.model.model_dump(mode="json")}
        current, errors = candidate, outcome.errors
    return {"record_id": item["record_id"], "kind": kind, "corrected": False,
            "attempts": max_attempts, "history": history, "record": current | {
                "metadata": metadata}}


def correction_stats(results: list[dict[str, Any]], max_attempts: int) -> dict[str, Any]:
    by_attempt = []
    remaining = len(results)
    for n in range(1, max_attempts + 1):
        fixed = sum(1 for r in results if r["corrected"] and r["attempts"] == n)
        by_attempt.append({"attempt": n, "records_in": remaining, "corrected": fixed,
                           "still_invalid": remaining - fixed,
                           "success_rate": round(fixed / remaining, 4) if remaining else None})
        remaining -= fixed
    corrected = [r for r in results if r["corrected"]]
    reasons: Counter[str] = Counter()
    for r in results:
        if not r["corrected"] and r["history"]:
            last = r["history"][-1]
            reasons.update(last.get("categories") or ["no_json_object"])
    return {
        "invalid_records": len(results),
        "corrected": len(corrected),
        "permanently_failed": len(results) - len(corrected),
        "correction_rate": round(len(corrected) / len(results), 4) if results else None,
        "target": 0.5,
        "mean_attempts_per_success": (round(sum(r["attempts"] for r in corrected)
                                            / len(corrected), 3) if corrected else None),
        "by_attempt": by_attempt,
        "remaining_failure_categories": dict(reasons),
    }


def correct_run(
    run_dir: Path, call: CallFn, template_path: Path = Path("prompts/corrector_v1.md"),
    max_attempts: int = 3, progress: Callable[[str], None] = print,
) -> dict[str, Any]:
    invalid = read_jsonl(latest(run_dir, "invalid"))
    template = template_path.read_text(encoding="utf-8")
    started = time.monotonic()
    results = []
    for i, item in enumerate(invalid, 1):
        results.append(correct_record(item, template, call, max_attempts))
        progress(f"correction {i}/{len(invalid)} "
                 f"{'fixed' if results[-1]['corrected'] else 'failed'} "
                 f"after {results[-1]['attempts']}")
    stamp = utc_stamp()
    stats = correction_stats(results, max_attempts) | {
        "run_id": run_dir.name, "stamp": stamp,
        "prompt": {str(template_path).replace("\\", "/"): sha256_file(template_path)},
        "seconds": round(time.monotonic() - started, 1),
    }
    write_jsonl(run_dir / f"corrections_{stamp}.jsonl", results)
    write_json(run_dir / f"correction_stats_{stamp}.json", stats)
    return stats
