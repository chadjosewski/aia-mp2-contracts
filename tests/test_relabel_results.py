"""tools/relabel_results.py rebuilds a run from a results folder and reproduces its labels."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from mp2.label_stage import latest
from mp2.runs import read_json

from .test_review import ROOT_LABELS, _labeled_run

TOOL = Path(__file__).resolve().parents[1] / "tools" / "relabel_results.py"


def _tool():
    spec = importlib.util.spec_from_file_location("relabel_results", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_relabel_reproduces_the_run(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    run = _labeled_run(tmp_path, terms_sheet_raw, agreement_raw)
    # a results folder as tools/export_results.py writes it
    results = tmp_path / "results" / run.name
    results.mkdir(parents=True)
    for prefix in ("validated_data", "schema_failure_modes"):
        shutil.copy(latest(run, prefix), results)
    shutil.copy(run / "pairs.jsonl", results / "pairs_20990101T000000Z.jsonl")
    shutil.copy(run / "agreements.jsonl", results / "agreements_20990101T000000Z.jsonl")
    shutil.copy(run / "plans_agreements.jsonl", results)

    out = _tool().relabel(results, ROOT_LABELS, with_corrected=False,
                          keep=tmp_path / "keep")
    report = read_json(out)
    original = read_json(latest(run, "failure_stats"))
    assert out.parent.name == "relabel" and out.name == f"{ROOT_LABELS.stem}_stats.json"
    assert report["pairs"] == original["pairs"]
    assert report["rates_overall"] == original["rates_overall"]
    assert report["spot_check"] == {}          # no human rounds in this folder
    assert (tmp_path / "keep" / run.name / "agreements.jsonl").exists()
