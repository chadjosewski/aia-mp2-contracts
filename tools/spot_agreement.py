"""Score any labels file against the human spot check.

The reviewer's answers become ground truth per flag: the system's flag where the reviewer
agreed, its opposite where the reviewer disagreed. Any later labels file (another
threshold version) or the judge can then be scored on the same pairs.

Usage: uv run python tools/spot_agreement.py runs/<run-id> [failure_labels_*.jsonl]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from mp2.label_stage import latest
from mp2.labels import FLAGS
from mp2.review import SPOT_FILE
from mp2.runs import read_jsonl


def human_truth(run: Path) -> dict[str, dict[str, bool]]:
    truth = {}
    for r in read_jsonl(run / SPOT_FILE):
        truth[r["pair_id"]] = {f: r["system_flags"][f] if r["reviewer_agrees"][f]
                               else not r["system_flags"][f] for f in FLAGS}
    return truth


def score(run: Path, labels_file: Path) -> dict[str, Any]:
    truth = human_truth(run)
    labels = {lab["pair_id"]: lab for lab in read_jsonl(labels_file)}
    rows = [(pid, labels[pid]["flags"], t) for pid, t in truth.items() if pid in labels]
    per_flag = {f: round(sum(flags[f] == t[f] for _, flags, t in rows) / len(rows), 3)
                for f in FLAGS}
    pairs = [pid for pid, flags, t in rows if all(flags[f] == t[f] for f in FLAGS)]
    return {
        "labels_file": labels_file.name,
        "pairs": len(rows),
        "pair_agreement": round(len(pairs) / len(rows), 3),
        "flag_agreement": per_flag,
        "still_disagree": {pid: [f for f in FLAGS if flags[f] != t[f]]
                           for pid, flags, t in rows if pid not in pairs},
    }


if __name__ == "__main__":
    run_dir = Path(sys.argv[1])
    path = Path(sys.argv[2]) if len(sys.argv) > 2 else latest(run_dir, "failure_labels")
    print(json.dumps(score(run_dir, path), indent=1))
