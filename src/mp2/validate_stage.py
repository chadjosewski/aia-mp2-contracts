"""Stage 2: validate every generated record and categorize the failures.

Writes, in the run directory:
- validated_data_{stamp}.json: the records that passed, by kind
- invalid_{stamp}.jsonl: the records that failed, each with its categorized errors
- schema_failure_modes_{stamp}.json: counts by category and by field, per kind and overall
"""

from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from mp2.runs import read_jsonl, utc_stamp, write_json, write_jsonl
from mp2.validation import ValidationOutcome, failure_modes, validate_record


def _error_dict(outcome: ValidationOutcome) -> list[dict[str, Any]]:
    out = []
    for e in outcome.errors:
        d = asdict(e)
        d["category"] = e.category.value
        out.append(d)
    return out


def validate_run(run_dir: Path) -> dict[str, Any]:
    started = time.perf_counter()
    stamp = utc_stamp()
    outcomes: dict[str, list[ValidationOutcome]] = {}
    for kind, name in (("terms_sheet", "terms_sheets.jsonl"), ("agreement", "agreements.jsonl")):
        outcomes[kind] = [validate_record(r, kind) for r in read_jsonl(run_dir / name)]

    validated = {
        kind: [o.model.model_dump(mode="json") for o in items if o.valid]
        for kind, items in outcomes.items()
    }
    invalid = [
        {"record_id": o.record_id, "kind": o.kind, "errors": _error_dict(o), "record": o.raw}
        for items in outcomes.values() for o in items if not o.valid
    ]
    report = {
        "run_id": run_dir.name,
        "stamp": stamp,
        "overall": failure_modes([o for items in outcomes.values() for o in items]),
        "by_kind": {kind: failure_modes(items) for kind, items in outcomes.items()},
        "seconds": round(time.perf_counter() - started, 3),
    }
    write_json(run_dir / f"validated_data_{stamp}.json", validated)
    write_jsonl(run_dir / f"invalid_{stamp}.jsonl", invalid)
    write_json(run_dir / f"schema_failure_modes_{stamp}.json", report)
    return report
