"""Stage 3 labels pairs whose agreement the correction loop repaired, and marks them."""

from __future__ import annotations

from mp2.label_stage import label_run, latest
from mp2.runs import read_json, read_jsonl, write_json, write_jsonl

from .test_review import ROOT_LABELS, _labeled_run


def test_corrected_agreement_is_labeled(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    run_dir = _labeled_run(tmp_path, terms_sheet_raw, agreement_raw)
    before = read_jsonl(latest(run_dir, "failure_labels"))
    base = read_json(latest(run_dir, "failure_stats"))["skipped_invalid_pairs"]
    assert before and not any(r["agreement_corrected"] for r in before)

    # pretend the first agreement failed validation and was repaired by stage 5
    data = read_json(latest(run_dir, "validated_data"))
    repaired = data["agreement"].pop(0)
    tid = repaired["metadata"]["trace_id"]
    write_json(run_dir / "validated_data_29990101T000000Z.json", data)

    skipped = label_run(run_dir, ROOT_LABELS, include_corrected=False)
    assert skipped["skipped_invalid_pairs"] == base + 1

    write_jsonl(run_dir / "corrections_29990101T000000Z.jsonl",
                [{"record_id": tid, "kind": "agreement", "corrected": True, "attempts": 1,
                  "history": [], "record": repaired}])
    report = label_run(run_dir, ROOT_LABELS)
    assert report["skipped_invalid_pairs"] == base
    assert report["pairs_with_corrected_agreement"] == 1
    rows = read_jsonl(latest(run_dir, "failure_labels"))
    assert len(rows) == len(before)
    assert [r["agreement_trace_id"] for r in rows if r["agreement_corrected"]] == [tid]
