"""Compare two labeled runs that share plans: validation, fit bands, flags, planted recall.

Usage: uv run python tools/compare_runs.py runs/run-001 runs/run-002
Prints one JSON object; the iteration log quotes it.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from mp2.label_stage import latest
from mp2.runs import read_json, read_jsonl
from mp2.schemas import FIT_BANDS, FitLevel

FITS = ["excellent", "good", "partial", "poor", "mismatch"]


def _plan_key(trace_id: str) -> tuple[int, int]:
    s, j = trace_id.rsplit("-ag", 1)[1].split("-")
    return int(s), int(j)


def summarise(run: Path) -> dict[str, Any]:
    schema = read_json(latest(run, "schema_failure_modes"))
    stats = read_json(latest(run, "failure_stats"))
    labels = read_jsonl(latest(run, "failure_labels"))
    plans = {(p["terms_sheet_index"], p["index"]): p
             for p in read_jsonl(run / "plans_agreements.jsonl")}
    agreements = {r["metadata"]["trace_id"]: r for r in read_jsonl(run / "agreements.jsonl")}

    in_band = sum(FIT_BANDS[FitLevel(lab["fit_level"])][0] <= lab["clause_overlap"]
                  < FIT_BANDS[FitLevel(lab["fit_level"])][1] for lab in labels)
    recall: Counter[str] = Counter()
    triggers: Counter[str] = Counter()
    for lab in labels:
        plan = plans[_plan_key(lab["agreement_trace_id"])]
        imp = lab["flags"]["implausible_commitment"]
        recall["implausible_planted" if plan["implausible_commitment"] else
               "implausible_unplanted"] += 1
        recall["implausible_planted_flagged" if plan["implausible_commitment"] else
               "implausible_unplanted_flagged"] += imp
        recall["vague_planted" if plan["vague_drafting"] else "vague_unplanted"] += 1
        recall["vague_planted_flagged" if plan["vague_drafting"] else
               "vague_unplanted_flagged"] += lab["flags"]["vague_language"]
        if imp:
            e = lab["evidence"]
            only_timeline = (bool(e["timeline"]) and not e["guarantee_phrases"]
                             and len(e["absolute_clauses"]) < 3)
            triggers["timeline_only"] += only_timeline
            triggers["timeline_any"] += bool(e["timeline"])

    licences = Counter()
    for rec in agreements.values():
        sched = rec.get("schedule") or {}
        end = sched.get("completion_date")
        start = sched.get("commencement_date")
        for lic in rec.get("licensure") or []:
            exp = lic.get("expires_date") if isinstance(lic, dict) else None
            licences["total"] += 1
            if exp and start and exp < start:
                licences["expired_before_start"] += 1
            elif exp and end and exp < end:
                licences["expires_before_completion"] += 1
    return {
        "run": run.name,
        "validation_rate": round(schema["overall"]["validation_rate"], 4),
        "agreement_validation_rate": round(schema["by_kind"]["agreement"]["validation_rate"], 4),
        "errors_by_category": schema["overall"]["errors_by_category"],
        "pairs": stats["pairs"],
        "in_fit_band": f"{in_band}/{len(labels)}",
        "rates_overall": stats["rates_overall"],
        "implausible_by_fit": {f: stats["rates_by_fit_level"][f]["implausible_commitment"]
                               for f in FITS},
        "planted_recall": dict(recall),
        "implausible_triggers": dict(triggers),
        "licences": dict(licences),
    }


if __name__ == "__main__":
    print(json.dumps([summarise(Path(p)) for p in sys.argv[1:]], indent=1))
