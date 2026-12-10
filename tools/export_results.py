"""Copy a run's reportable outputs from runs/ (git-ignored) into results/<run>/.

Files keep their stage timestamps; the three generated-data files get the generation
stamp so they follow the course's `{name}_{timestamp}.jsonl` pattern:
terms_sheets_{stamp}.jsonl (job descriptions), agreements_{stamp}.jsonl (resumes) and
pairs_{stamp}.jsonl. Raw model call logs (calls.jsonl) and server logs are left out.

Before anything is written, every exported file is searched for local details: the
machine, account and path strings listed one per line in tools/local_identifiers.txt
(git-ignored), plus drive paths and loopback addresses. Any hit stops the export.

Usage: uv run python tools/export_results.py runs/run-002 [runs/run-001 ...]
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

from mp2.runs import read_jsonl

LATEST = ["validated_data", "invalid", "schema_failure_modes", "failure_labels",
          "failure_stats", "corrections", "correction_stats", "pipeline_summary"]
FIXED = ["run.json", "timing_generate.json", "plans_terms_sheets.jsonl",
         "plans_agreements.jsonl", "api_timing.json", "spot_check_sample.json",
         "spot_check_human.jsonl", "reused_terms_sheets.json", "judge_eval.jsonl",
         "judge_eval_summary.json",
         # iteration 4: judge model and prompt; iteration 5: spot-check round 2
         "api_timing_qwen122b.json", "api_timing_qwen36_v1.json",
         "judge_eval_qwen36.jsonl", "judge_eval_qwen36_summary.json",
         "judge_eval_qwen36_think.jsonl",
         "judge_eval_qwen36_v2.jsonl", "judge_eval_qwen36_v2_summary.json",
         "spot_check_sample_r2.json", "spot_check_human_r2.jsonl",
         "judge_eval_r2_qwen36_v1.jsonl", "judge_eval_r2_qwen36_v1_summary.json",
         "judge_eval_r2_qwen36_v2.jsonl", "judge_eval_r2_qwen36_v2_summary.json"]
GENERATED = {"terms_sheets.jsonl": "terms_sheets", "agreements.jsonl": "agreements",
             "pairs.jsonl": "pairs"}
BUILTIN = [r"[A-Za-z]:\\\\", r"[A-Za-z]:/", r"127\.0\.0\.1", r"localhost", r"/Users/",
           r"/home/", r"/Volumes/"]


def _patterns(root: Path) -> list[re.Pattern[str]]:
    ids = root / "tools" / "local_identifiers.txt"
    words = [w.strip() for w in ids.read_text(encoding="utf-8").splitlines()
             if w.strip() and not w.startswith("#")] if ids.exists() else []
    if not words:
        raise SystemExit("tools/local_identifiers.txt is missing or empty; refusing to export")
    return [re.compile(re.escape(w), re.IGNORECASE) for w in words] + \
        [re.compile(p) for p in BUILTIN]


def _latest(run: Path, prefix: str) -> Path | None:
    found = sorted(run.glob(f"{prefix}_*"))
    return found[-1] if found else None


def export(run: Path, root: Path) -> list[Path]:
    stamp = read_jsonl(run / "agreements.jsonl")[0]["metadata"]["generated_at"][:19]
    stamp = stamp.replace("-", "").replace(":", "") + "Z"
    plan: list[tuple[Path, str]] = []
    for name, base in GENERATED.items():
        plan.append((run / name, f"{base}_{stamp}.jsonl"))
    for prefix in LATEST:
        if (p := _latest(run, prefix)) is not None:
            plan.append((p, p.name))
    for name in FIXED:
        if (run / name).exists():
            plan.append((run / name, name))
    for png in sorted((run / "visualizations").glob("*.png")):
        plan.append((png, f"visualizations/{png.name}"))

    patterns = _patterns(root)
    hits = []
    for src, _ in plan:
        if src.suffix == ".png":
            continue
        text = src.read_text(encoding="utf-8")
        for pat in patterns:
            if m := pat.search(text):
                hits.append(f"{src.name}: '{m.group(0)}'")
    if hits:
        raise SystemExit("local details found, nothing exported:\n  " + "\n  ".join(hits))

    out = root / "results" / run.name
    if out.exists():
        shutil.rmtree(out)
    written = []
    for src, rel in plan:
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        written.append(dest)
    return written


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    for arg in sys.argv[1:]:
        files = export(Path(arg), root)
        print(f"{arg}: {len(files)} files -> results/{Path(arg).name}")
