"""Evaluate the optional LLM judge on a run.

Sample: the 10 human spot-check pairs plus N random other labeled pairs (seeded). For each
pair the judge reviews the terms sheet and agreement once; verdicts are appended to
judge_eval.jsonl as they arrive, so an interrupted evaluation resumes.

Reported in judge_eval_summary.json:
- against the human spot check (implausible and vague): hit rate on pairs the reviewer
  judged positive and on pairs judged negative, not only overall agreement;
- against the planted flaws on all evaluated pairs (what the generator was told to write);
- against the rule labels (agreement, both directions);
- latency per verdict and how many verdicts failed to parse.

The judge is not calibrated by this: the human set is 10 pairs.

Usage: uv run python tools/judge_eval.py runs/<run-id> [--config config.toml] [--n 50]
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from pathlib import Path
from typing import Any

from mp2.config import load_config
from mp2.judge import Judge
from mp2.label_stage import latest
from mp2.review import round_files
from mp2.runs import append_jsonl, read_json, read_jsonl, write_json
from mp2.schemas import Agreement, TermsSheet

FLAG_MAP = {"implausible_commitment": "has_implausible_commitments",
            "vague_language": "has_vague_language"}
PLAN_MAP = {"implausible_commitment": "implausible_commitment",
            "vague_language": "vague_drafting"}


def _truth(run: Path, human_file: str) -> dict[str, dict[str, bool]]:
    rows = read_jsonl(run / human_file)
    return {r["pair_id"]: {f: r["system_flags"][f] if r["reviewer_agrees"][f]
                           else not r["system_flags"][f] for f in FLAG_MAP} for r in rows}


def _rates(pairs: list[tuple[bool, bool]]) -> dict[str, Any]:
    pos = [j for t, j in pairs if t]
    neg = [j for t, j in pairs if not t]
    return {
        "n": len(pairs),
        "agreement": round(sum(t == j for t, j in pairs) / len(pairs), 3) if pairs else None,
        "positives": len(pos),
        "hit_rate_on_positives": round(sum(pos) / len(pos), 3) if pos else None,
        "negatives": len(neg),
        "hit_rate_on_negatives": round(sum(not j for j in neg) / len(neg), 3) if neg else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--config", default="config.toml")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--tag", default="",
                    help="suffix for output files, e.g. _qwen36 (keeps earlier judges' results)")
    ap.add_argument("--prompt", default=None, help="judge prompt file (default judge_v2)")
    ap.add_argument("--round", type=int, default=1,
                    help="spot-check round whose pairs and human labels are used")
    args = ap.parse_args()
    sample_file, human_file = round_files(args.round)
    run = Path(args.run_dir)
    config = load_config(Path(args.config))
    if config.judge is None:
        raise SystemExit("config has no [judge] section")

    labels = {lab["pair_id"]: lab for lab in read_jsonl(latest(run, "failure_labels"))}
    data = read_json(latest(run, "validated_data"))
    sheets = {r["metadata"]["trace_id"]: r for r in data["terms_sheet"]}
    agreements = {r["metadata"]["trace_id"]: r for r in data["agreement"]}
    plans = {(p["terms_sheet_index"], p["index"]): p
             for p in read_jsonl(run / "plans_agreements.jsonl")}

    spot = read_json(run / sample_file)["pair_ids"]
    others = sorted(set(labels) - set(spot))
    sample = spot + random.Random("judge-eval").sample(others, args.n)

    out = run / f"judge_eval{args.tag}.jsonl"
    done = {r["pair_id"] for r in read_jsonl(out)}
    judge = Judge(config.judge, prompt=Path(args.prompt)) if args.prompt else Judge(config.judge)
    prompt_name = judge.prompt_name
    for i, pid in enumerate(sample, 1):
        if pid in done:
            continue
        lab = labels[pid]
        result = judge.review(TermsSheet.model_validate(sheets[lab["terms_sheet_trace_id"]]),
                              Agreement.model_validate(agreements[lab["agreement_trace_id"]]))
        append_jsonl(out, {
            "pair_id": pid, "in_spot_check": pid in spot,
            "verdict": result.parsed.model_dump() if result.parsed else None,
            "error": result.error, "latency_seconds": result.latency_seconds,
            "model": result.reported_model,
        })
        print(f"judge {i}/{len(sample)} {'ok' if result.parsed else 'FAILED'} "
              f"{result.latency_seconds:.1f}s", flush=True)

    rows = [r for r in read_jsonl(out) if r["pair_id"] in set(sample)]
    ok = [r for r in rows if r["verdict"]]
    truth = _truth(run, human_file)
    summary: dict[str, Any] = {
        "run": run.name, "judge_model": config.judge.model, "prompt": prompt_name,
        "spot_check_round": args.round,
        "pairs": len(rows), "verdicts": len(ok), "failed": len(rows) - len(ok),
        "latency_seconds": {
            "median": statistics.median(r["latency_seconds"] for r in rows),
            "max": max(r["latency_seconds"] for r in rows),
        },
        "vs_human_spot_check": {}, "vs_planted_flaws": {}, "vs_rule_labels": {},
        "mean_quality_score_by_fit": {},
    }
    for flag, field in FLAG_MAP.items():
        summary["vs_human_spot_check"][flag] = _rates(
            [(truth[r["pair_id"]][flag], r["verdict"][field]) for r in ok
             if r["pair_id"] in truth])
        planted = []
        for r in ok:
            s, j = labels[r["pair_id"]]["agreement_trace_id"].rsplit("-ag", 1)[1].split("-")
            planted.append((plans[(int(s), int(j))][PLAN_MAP[flag]], r["verdict"][field]))
        summary["vs_planted_flaws"][flag] = _rates(planted)
        summary["vs_rule_labels"][flag] = _rates(
            [(labels[r["pair_id"]]["flags"][flag], r["verdict"][field]) for r in ok])
    by_fit: dict[str, list[float]] = {}
    for r in ok:
        by_fit.setdefault(labels[r["pair_id"]]["fit_level"], []).append(
            r["verdict"]["overall_quality_score"])
    summary["mean_quality_score_by_fit"] = {k: round(statistics.mean(v), 3)
                                            for k, v in by_fit.items()}
    write_json(run / f"judge_eval{args.tag}_summary.json", summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
