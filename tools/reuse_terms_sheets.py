"""Start a run from another run's terms sheets, so only the agreement prompt differs.

Copies <src>/terms_sheets.jsonl into <dst>/ with each trace id renamed to the new run,
and records where they came from in <dst>/reused_terms_sheets.json. `mp2 generate <dst>`
then skips the terms sheets and generates only the agreements. The seed must be the same
so the plans match.

Usage: uv run python tools/reuse_terms_sheets.py runs/run-001 runs/run-002
"""

from __future__ import annotations

import sys
from pathlib import Path

from mp2.runs import read_jsonl, sha256_file, write_json, write_jsonl


def main(src: Path, dst: Path) -> None:
    if (dst / "terms_sheets.jsonl").exists() or (dst / "agreements.jsonl").exists():
        raise SystemExit(f"{dst} already has records; refusing to overwrite")
    dst.mkdir(parents=True, exist_ok=True)
    records = read_jsonl(src / "terms_sheets.jsonl")
    for r in records:
        r["metadata"]["trace_id"] = r["metadata"]["trace_id"].replace(src.name, dst.name, 1)
    write_jsonl(dst / "terms_sheets.jsonl", records)
    write_json(dst / "reused_terms_sheets.json", {
        "source_run": src.name,
        "source_sha256": sha256_file(src / "terms_sheets.jsonl"),
        "records": len(records),
    })
    print(f"{len(records)} terms sheets copied from {src.name} to {dst.name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
