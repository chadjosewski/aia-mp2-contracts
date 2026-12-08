"""Pilot check: does each agreement contain the clauses its plan asked for?

Compares the planned clause types with the normalized headings the model wrote, and the
planned overlap with the measured Jaccard against the terms sheet's asked clauses.
Usage: uv run python tools/pilot_check.py runs/<run-id>
"""

from __future__ import annotations

import sys
from pathlib import Path

from mp2.runs import read_jsonl
from mp2.taxonomy import jaccard, normalize_clause, normalize_set


def main(run_dir: Path) -> None:
    sheets = {i: p for i, p in enumerate(read_jsonl(run_dir / "plans_terms_sheets.jsonl"))}
    plans = {(p["terms_sheet_index"], p["index"]): p
             for p in read_jsonl(run_dir / "plans_agreements.jsonl")}
    rows = []
    unmatched: list[str] = []
    for rec in read_jsonl(run_dir / "agreements.jsonl"):
        tid = rec["metadata"]["trace_id"]
        s, j = tid.rsplit("-ag", 1)[1].split("-")
        plan = plans[(int(s), int(j))]
        sheet = sheets[int(s)]
        headings = [c.get("heading", "") for c in rec.get("clauses", [])]
        for h in headings:
            if normalize_clause(h) is None:
                unmatched.append(h)
        wrote = normalize_set(headings)
        planned = set(plan["include_clauses"])
        asked = set(sheet["required_clauses"] + sheet["preferred_clauses"])
        rows.append((tid.split("-")[-2] + "-" + tid.split("-")[-1], plan["fit_level"],
                     plan["drafting_style"], round(plan["target_overlap"], 2),
                     round(jaccard(wrote, asked), 2), len(planned - wrote), len(wrote - planned),
                     rec.get("insurance", {}).get("professional_liability_usd"),
                     plan["professional_liability_usd"], rec.get("risk_level"),
                     plan["risk_level"]))
    print("id fit style planned_J measured_J missing extra PL(wrote/plan) risk(wrote/plan)")
    for r in rows:
        print(f"{r[0]:8} {r[1]:9} {r[2]:27} {r[3]:.2f} {r[4]:.2f} {r[5]} {r[6]} "
              f"{r[7]}/{r[8]} {r[9]}/{r[10]}")
    print("headings the taxonomy did not recognise:", unmatched or "none")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
