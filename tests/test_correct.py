"""The correction loop with a fake model: fixes on attempt 2, or never."""

from __future__ import annotations

import copy
from pathlib import Path

from mp2.correct import correct_record, correction_stats
from mp2.llm import Attempt, CallResult, RawObject
from mp2.validation import validate_record

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "prompts/corrector_v1.md").read_text(encoding="utf-8")


def _invalid_item(agreement_raw):
    bad = copy.deepcopy(agreement_raw)
    bad["client"]["email"] = "not-an-email"
    outcome = validate_record(bad, "agreement")
    errors = [{"category": e.category.value, "field_path": e.field_path,
               "error_type": e.error_type, "message": e.message,
               "invalid_value": e.invalid_value} for e in outcome.errors]
    return {"record_id": "ag-0001", "kind": "agreement", "errors": errors, "record": bad}


def test_fixed_on_second_attempt(agreement_raw) -> None:
    item = _invalid_item(agreement_raw)
    prompts = []

    def call(messages):
        prompts.append(messages[0]["content"])
        body = copy.deepcopy(item["record"])
        body.pop("metadata")
        if len(prompts) == 2:
            body["client"]["email"] = "d.ruiz@harbor-county.example"
        return CallResult(parsed=RawObject(**body), attempts=[Attempt(attempt=1)])

    result = correct_record(item, TEMPLATE, call)
    assert result["corrected"] and result["attempts"] == 2
    assert result["record"]["metadata"]["trace_id"] == "ag-0001"   # pipeline metadata kept
    assert "client.email: format_violation" in prompts[0]
    assert "metadata" not in prompts[0].split("## Original data")[1]


def test_permanent_failure_and_stats(agreement_raw) -> None:
    item = _invalid_item(agreement_raw)

    def never(messages):
        return CallResult(parsed=None, attempts=[Attempt(attempt=1, valid=False)])

    failed = correct_record(item, TEMPLATE, never)
    assert not failed["corrected"] and failed["attempts"] == 3

    ok = {"record_id": "x", "kind": "agreement", "corrected": True, "attempts": 1,
          "history": [{"attempt": 1, "valid": True}]}
    stats = correction_stats([ok, failed], 3)
    assert stats["correction_rate"] == 0.5
    assert stats["by_attempt"][0] == {"attempt": 1, "records_in": 2, "corrected": 1,
                                      "still_invalid": 1, "success_rate": 0.5}
    assert stats["remaining_failure_categories"] == {"no_json_object": 1}


def test_no_invalid_records() -> None:
    stats = correction_stats([], 3)
    assert stats["correction_rate"] is None and stats["invalid_records"] == 0
