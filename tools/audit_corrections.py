"""Audit a correction loop: genuine repairs versus masked ones.

A correction is "genuine" when it changes only the top-level fields its errors named and
fills nothing with placeholder values. It is "masked" when it passes the schema by
inventing data: a fee or insurance limit under 1,000 USD, an empty clause list, or a
top-level field that was missing and is now filled. It is "wider" when it also changes
fields the errors did not name.

Usage: uv run python tools/audit_corrections.py runs/<run-id>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from mp2.label_stage import latest
from mp2.runs import read_jsonl


def _clean(value: Any) -> Any:
    """Drop None values so a field added as null does not count as a change."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


def audit(run: Path) -> dict[str, Any]:
    invalid = {i["record_id"]: i for i in read_jsonl(latest(run, "invalid"))}
    rows = []
    for c in read_jsonl(latest(run, "corrections")):
        before = _clean(invalid[c["record_id"]]["record"] or {})
        after = _clean(c["record"])
        named = {e["field_path"].split("[")[0].split(".")[0] or "(record)"
                 for e in invalid[c["record_id"]]["errors"]}
        changed = {k for k in set(before) | set(after)
                   if k != "metadata" and before.get(k) != after.get(k)}
        placeholders = []
        fees = after.get("fees") or {}
        if isinstance(fees, dict) and fees.get("fee_amount_usd", 10**9) < 1000:
            placeholders.append(f"fee_amount_usd={fees.get('fee_amount_usd')}")
        ins = after.get("insurance") or {}
        if isinstance(ins, dict) and ins.get("professional_liability_usd", 10**9) < 1000:
            placeholders.append("professional_liability_usd under 1000")
        if not after.get("clauses"):
            placeholders.append("no clauses")
        filled = sorted(k for k in named if k in after and k not in before)
        if c["corrected"] and (placeholders or filled):
            verdict = "masked"
        elif c["corrected"] and changed - named:
            verdict = "wider"
        elif c["corrected"]:
            verdict = "genuine"
        else:
            verdict = "failed"
        rows.append({"record_id": c["record_id"], "verdict": verdict, "attempts": c["attempts"],
                     "errors_in": sorted(named), "changed": sorted(changed),
                     "filled_missing": filled, "placeholders": placeholders})
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    return {"run": run.name, "records": len(rows), "verdicts": counts, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=1))
