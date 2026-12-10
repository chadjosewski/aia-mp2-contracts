"""Stage 4: the six charts render, with the rule annotations taken from the labels config."""

from __future__ import annotations

from mp2.charts import make_charts, rule_lines
from mp2.label_stage import flags_frame, latest
from mp2.labels import FLAGS, load_thresholds
from mp2.runs import read_json, read_jsonl

from .test_review import ROOT_LABELS, _labeled_run


def test_rule_lines_follow_the_config() -> None:
    cfg = load_thresholds(ROOT_LABELS)
    rules = rule_lines(cfg)
    assert set(rules) == set(FLAGS)
    assert f"{cfg['overlap']['low_overlap_below']:.2f}" in rules["low_overlap"]
    assert rule_lines(None) == {}


def test_six_charts(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    run_dir = _labeled_run(tmp_path, terms_sheet_raw, agreement_raw)
    df = flags_frame(read_jsonl(latest(run_dir, "failure_labels")))
    schema = read_json(latest(run_dir, "schema_failure_modes"))
    paths = make_charts(df, schema, tmp_path / "viz", load_thresholds(ROOT_LABELS))
    assert len(paths) == 6 and all(p.exists() and p.stat().st_size > 0 for p in paths)
