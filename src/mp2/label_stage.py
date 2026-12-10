"""Stage 3 over a run: label every pair whose two records validated (or were repaired by
the correction loop, stage 5), then summarise.

Writes failure_labels_{stamp}.jsonl (one record per pair, with evidence) and
failure_stats_{stamp}.json (rates overall, by fit level, drafting style, niche flag and
agreement risk level, and the correlation matrix of the six flags).
"""

from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

from mp2.labels import FLAGS, PairLabels, label_pair, load_thresholds
from mp2.runs import read_json, read_jsonl, utc_stamp, write_json, write_jsonl
from mp2.schemas import Agreement, TermsSheet


def latest(run_dir: Path, prefix: str) -> Path:
    found = sorted(run_dir.glob(f"{prefix}_*"))
    if not found:
        raise FileNotFoundError(f"no {prefix}_* file in {run_dir}; run the earlier stage first")
    return found[-1]


def flags_frame(labels: list[dict[str, Any]]) -> pd.DataFrame:
    """One row per labeled pair (records as written to failure_labels_*.jsonl)."""
    rows = []
    for lab in labels:
        row = {f: int(v) for f, v in lab["flags"].items()}
        row.update(fit_level=lab["fit_level"], drafting_style=lab["drafting_style"],
                   is_niche_project=lab["is_niche_project"],
                   clause_overlap=lab["clause_overlap"],
                   agreement_risk_level=lab["agreement_risk_level"],
                   any_failure=int(any(lab["flags"].values())))
        rows.append(row)
    return pd.DataFrame(rows)


def _rates(df: pd.DataFrame, by: str) -> dict[str, dict[str, float]]:
    cols = list(FLAGS) + ["any_failure"]
    out = df.groupby(by)[cols].mean().round(4)
    out["pairs"] = df.groupby(by).size()
    return {str(k): v for k, v in out.to_dict(orient="index").items()}


def stats(df: pd.DataFrame) -> dict[str, Any]:
    cols = list(FLAGS)
    corr = df[cols].corr().round(4)
    return {
        "pairs": len(df),
        "rates_overall": df[cols + ["any_failure"]].mean().round(4).to_dict(),
        "mean_overlap_by_fit": df.groupby("fit_level")["clause_overlap"].mean().round(4).to_dict(),
        "rates_by_fit_level": _rates(df, "fit_level"),
        "rates_by_drafting_style": _rates(df, "drafting_style"),
        "rates_by_niche": _rates(df, "is_niche_project"),
        "rates_by_agreement_risk_level": _rates(df, "agreement_risk_level"),
        # constant columns (a flag that never fires) have no correlation: null, not 0
        "flag_correlation": corr.where(corr.notna(), None).to_dict(),
    }


def corrected_records(run_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Records the correction loop repaired (latest corrections_*.jsonl), by kind."""
    found = sorted(run_dir.glob("corrections_*.jsonl"))
    out: dict[str, list[dict[str, Any]]] = {"terms_sheet": [], "agreement": []}
    if found:
        for r in read_jsonl(found[-1]):
            if r.get("corrected") and r.get("kind") in out:
                out[r["kind"]].append(r["record"])
    return out


def label_run(run_dir: Path, thresholds: Path = Path("config/labels_v3.toml"),
              include_corrected: bool = True) -> dict[str, Any]:
    """Label every pair whose records validated, or were repaired by the correction loop."""
    started = time.perf_counter()
    cfg = load_thresholds(thresholds)
    validated = read_json(latest(run_dir, "validated_data"))
    sheets = {r["metadata"]["trace_id"]: TermsSheet.model_validate(r)
              for r in validated["terms_sheet"]}
    agreements = {r["metadata"]["trace_id"]: Agreement.model_validate(r)
                  for r in validated["agreement"]}
    corrected_ids: set[str] = set()
    if include_corrected:
        repaired = corrected_records(run_dir)
        for r in repaired["terms_sheet"]:
            sheets.setdefault(r["metadata"]["trace_id"], TermsSheet.model_validate(r))
        for r in repaired["agreement"]:
            tid = r["metadata"]["trace_id"]
            if tid not in agreements:
                agreements[tid] = Agreement.model_validate(r)
                corrected_ids.add(tid)
    labels: list[PairLabels] = []
    skipped = 0
    for pair in read_jsonl(run_dir / "pairs.jsonl"):
        s = sheets.get(pair["terms_sheet_trace_id"])
        a = agreements.get(pair["agreement_trace_id"])
        if s is None or a is None:
            skipped += 1
            continue
        labels.append(label_pair(s, a, pair, cfg))

    stamp = utc_stamp()
    records = [asdict(lab) | {"any_failure": lab.any_failure,
                              "agreement_corrected": lab.agreement_trace_id in corrected_ids}
               for lab in labels]
    write_jsonl(run_dir / f"failure_labels_{stamp}.jsonl", records)
    report = stats(flags_frame(records)) if labels else {"pairs": 0}
    report |= {"run_id": run_dir.name, "stamp": stamp, "skipped_invalid_pairs": skipped,
               "pairs_with_corrected_agreement": len(corrected_ids & {
                   lab.agreement_trace_id for lab in labels}),
               "thresholds": str(thresholds).replace("\\", "/"),
               "seconds": round(time.perf_counter() - started, 3)}
    write_json(run_dir / f"failure_stats_{stamp}.json", report)
    return report
