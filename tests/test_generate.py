"""Stages 1 and 2 end to end, with a fake model in place of the endpoint."""

from __future__ import annotations

import copy
from pathlib import Path

from mp2.config import Config, RunSettings
from mp2.generate import generate
from mp2.llm import Attempt, CallResult, LLMSettings, RawObject
from mp2.runs import read_jsonl
from mp2.validate_stage import validate_run

ROOT = Path(__file__).resolve().parents[1]


def _config(tmp_path: Path) -> Config:
    return Config(
        generator=LLMSettings(base_url="http://fake/v1", model="fake", temperature=0.8),
        run=RunSettings(
            terms_sheets=2,
            agreements_per_sheet=(5, 5),
            terms_sheet_prompt=ROOT / "prompts/terms_sheet_v1.md",
            agreement_prompt=ROOT / "prompts/agreement_v1.md",
            styles_path=ROOT / "prompts/styles_v1.toml",
            runs_dir=tmp_path,
        ),
    )


def _fake(terms_sheet_raw, agreement_raw):
    prompts: list[str] = []

    def call(messages):
        text = messages[0]["content"]
        prompts.append(text)
        if "Return one JSON object" in text and "terms sheet for this project" in text:
            body = copy.deepcopy(terms_sheet_raw)
        else:
            body = copy.deepcopy(agreement_raw)
            if len(prompts) % 4 == 0:            # every fourth agreement: a bad email
                body["client"]["email"] = "not-an-email"
        body.pop("metadata", None)
        body["metadata"] = {"trace_id": "model-made-this-up"}   # must be replaced
        return CallResult(parsed=RawObject(**body), attempts=[Attempt(attempt=1)])

    return call, prompts


def test_generate_and_validate(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    call, prompts = _fake(terms_sheet_raw, agreement_raw)
    run_dir = generate(_config(tmp_path), "t1", call=call, progress=lambda _: None)

    sheets = read_jsonl(run_dir / "terms_sheets.jsonl")
    agreements = read_jsonl(run_dir / "agreements.jsonl")
    pairs = read_jsonl(run_dir / "pairs.jsonl")
    assert len(sheets) == 2 and len(agreements) == 10 and len(pairs) == 10
    assert sheets[0]["metadata"]["trace_id"] == "t1-ts000"
    assert agreements[0]["metadata"]["terms_sheet_trace_id"] in {"t1-ts000", "t1-ts001"}
    assert all("$" not in p for p in prompts)           # every placeholder was filled

    report = validate_run(run_dir)
    assert report["by_kind"]["terms_sheet"]["validation_rate"] == 1.0
    assert report["by_kind"]["agreement"]["invalid"] >= 1
    assert report["overall"]["errors_by_category"] == {
        "format_violation": report["by_kind"]["agreement"]["invalid"]
    }

    # a second call resumes and generates nothing new
    call2, prompts2 = _fake(terms_sheet_raw, agreement_raw)
    generate(_config(tmp_path), "t1", call=call2, progress=lambda _: None)
    assert prompts2 == []
    assert len(read_jsonl(run_dir / "agreements.jsonl")) == 10


def test_unparsed_response_is_kept_as_invalid(tmp_path, terms_sheet_raw, agreement_raw) -> None:
    def call(messages):
        return CallResult(
            parsed=None,
            attempts=[Attempt(attempt=1, raw_response="Sure! Here is", valid=False)],
            error=None,
        )

    run_dir = generate(_config(tmp_path), "t2", call=call, progress=lambda _: None)
    report = validate_run(run_dir)
    assert report["overall"]["valid"] == 0
    assert report["overall"]["invalid"] == 12
