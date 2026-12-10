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


def test_round_two_excludes_round_one(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    from mp2.review import SAMPLE_FILE, prepare_sample, round_files

    run_dir = _labeled_run(tmp_path, terms_sheet_raw, agreement_raw)
    assert round_files(1) == (SAMPLE_FILE, SPOT_FILE)
    first = prepare_sample(run_dir, 1)
    second = prepare_sample(run_dir, 2)
    assert first and not set(first) & set(second)
    assert (run_dir / round_files(2)[0]).exists()
    # round 2 answers land in their own file; round 1's file is untouched
    run_review(run_dir, ask=lambda _: "a", say=lambda _: None, llm_assisted=True, round_no=2)
    assert not (run_dir / SPOT_FILE).exists()
    assert len(read_jsonl(run_dir / round_files(2)[1])) == len(second)
    assert summarise(run_dir, round_no=2)["pair_agreement"] == (1.0 if second else None)
