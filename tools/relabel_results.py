"""Re-label a published results folder with any labels config, to reproduce the iteration log.

The iteration log compares rule versions on the same data. runs/ is not published, so this
rebuilds the stage-3 inputs from results/<run-id>/ (validated data, pairs, corrections) in a
temporary folder, labels them, and writes only the statistics to
results/<run-id>/relabel/<labels-version>[_with_corrected]_stats.json.

Usage:
    uv run python tools/relabel_results.py results/run-002 config/labels_v2.toml [--with-corrected]
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from mp2.label_stage import label_run, latest
from mp2.labels import FLAGS
from mp2.review import round_files
from mp2.runs import read_jsonl, write_json


def spot_agreement(results: Path, labels: list[dict]) -> dict:
    """Score labels against each human spot-check round in the folder.

    The reviewer's answers become ground truth per flag: the flag shown where the reviewer
    agreed, its opposite where the reviewer disagreed.
    """
    by_pair = {lab["pair_id"]: lab for lab in labels}
    out = {}
    for n in (1, 2, 3):
        human = results / round_files(n)[1]
        if not human.exists():
            continue
        rows = [r for r in read_jsonl(human) if r["pair_id"] in by_pair]
        hits = {f: 0 for f in FLAGS}
        pairs_ok = 0
        for r in rows:
            ok = True
            for f in FLAGS:
                truth = r["system_flags"][f] if r["reviewer_agrees"][f] else not r["system_flags"][f]
                same = by_pair[r["pair_id"]]["flags"][f] == truth
                hits[f] += same
                ok &= same
            pairs_ok += ok
        out[f"round_{n}"] = {"pairs": len(rows),
                             "pair_agreement": round(pairs_ok / len(rows), 3) if rows else None,
                             "flag_agreement": {f: round(hits[f] / len(rows), 3) for f in FLAGS}
                             if rows else {}}
    return out


def _build(results: Path, run: Path, with_corrected: bool) -> None:
    """Stage-3 inputs (and what tools/compare_runs.py reads) from a results folder."""
    run.mkdir(parents=True)
    shutil.copy(latest(results, "validated_data"), run)
    shutil.copy(latest(results, "schema_failure_modes"), run)
    shutil.copy(latest(results, "pairs"), run / "pairs.jsonl")
    shutil.copy(latest(results, "agreements"), run / "agreements.jsonl")
    shutil.copy(results / "plans_agreements.jsonl", run)
    if with_corrected and list(results.glob("corrections_*.jsonl")):
        shutil.copy(latest(results, "corrections"), run)


def relabel(results: Path, thresholds: Path, with_corrected: bool,
            keep: Path | None = None) -> Path:
    """keep: also leave the rebuilt, labeled run folder there (for tools/compare_runs.py)."""
    with tempfile.TemporaryDirectory() as tmp:
        run = (keep if keep else Path(tmp)) / results.name
        if run.exists():
            shutil.rmtree(run)
        _build(results, run, with_corrected)
        report = label_run(run, thresholds, include_corrected=with_corrected)
        report["spot_check"] = spot_agreement(results, read_jsonl(latest(run, "failure_labels")))
    for key in ("stamp", "seconds"):
        report.pop(key, None)
    report["source"] = f"results/{results.name}"
    report["labels_with_corrected"] = with_corrected
    out = results / "relabel"
    out.mkdir(exist_ok=True)
    name = thresholds.stem + ("_with_corrected" if with_corrected else "") + "_stats.json"
    write_json(out / name, report)
    return out / name


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results_dir")
    ap.add_argument("thresholds")
    ap.add_argument("--with-corrected", action="store_true")
    ap.add_argument("--keep", default=None,
                    help="also keep the rebuilt run folder under this directory, e.g. runs/relabel")
    args = ap.parse_args()
    path = relabel(Path(args.results_dir), Path(args.thresholds), args.with_corrected,
                   Path(args.keep) if args.keep else None)
    print(path.as_posix())


if __name__ == "__main__":
    main()
