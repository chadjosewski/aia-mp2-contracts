from __future__ import annotations

from collections import Counter

from mp2.generate import generate
from mp2.label_stage import label_run
from mp2.review import SPOT_FILE, run_review, summarise
from mp2.runs import read_jsonl
from mp2.validate_stage import validate_run

from .test_generate import _config, _fake

ROOT_LABELS = _config.__globals__["ROOT"] / "config/labels_v2.toml"


def _labeled_run(tmp_path, terms_sheet_raw, agreement_raw):
    call, _ = _fake(terms_sheet_raw, agreement_raw)
    run_dir = generate(_config(tmp_path), "t1", call=call, progress=lambda _: None)
    validate_run(run_dir)
    label_run(run_dir, ROOT_LABELS)
    return run_dir


def test_review_saves_and_resumes(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    run_dir = _labeled_run(tmp_path, terms_sheet_raw, agreement_raw)
    # first session: one pair (six answers, one disagreement), then quit
    answers = iter(["y", "a", "d", "too strict", "a", "a", "a", "a", "q"])
    run_review(run_dir, ask=lambda _: next(answers), say=lambda _: None)
    rows = read_jsonl(run_dir / SPOT_FILE)
    assert len(rows) == 1 and rows[0]["llm_assisted"] is True
    assert rows[0]["pair_agrees"] is False and list(rows[0]["notes"].values()) == ["too strict"]

    # second session resumes; agrees with everything left
    run_review(run_dir, ask=lambda _: "a", say=lambda _: None, llm_assisted=True)
    rows = read_jsonl(run_dir / SPOT_FILE)
    labeled = {r["pair_id"] for r in rows}
    assert len(rows) <= 10 and len(labeled) == len(rows)
    fits = Counter(r["fit_level"] for r in rows)
    assert all(n <= 2 for n in fits.values())

    summary = summarise(run_dir)
    assert summary["pairs_reviewed"] == len(rows)
    assert summary["pair_agreement"] == round((len(rows) - 1) / len(rows), 3)
