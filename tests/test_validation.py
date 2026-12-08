from __future__ import annotations

from typing import Any

import pytest

from mp2.schemas import Agreement, TermsSheet
from mp2.validation import ErrorCategory, failure_modes, validate_record


def _categories(raw: dict[str, Any], kind: str = "agreement") -> set[ErrorCategory]:
    outcome = validate_record(raw, kind)
    assert not outcome.valid
    return {e.category for e in outcome.errors}


def test_fixtures_are_valid(terms_sheet_raw, agreement_raw) -> None:
    assert isinstance(validate_record(terms_sheet_raw, "terms_sheet").model, TermsSheet)
    assert isinstance(validate_record(agreement_raw, "agreement").model, Agreement)


def test_missing_field(agreement_raw) -> None:
    del agreement_raw["fees"]
    assert _categories(agreement_raw) == {ErrorCategory.MISSING_FIELD}


def test_empty_required_clause_list_is_missing(terms_sheet_raw) -> None:
    terms_sheet_raw["requirements"]["required_clauses"] = []
    assert _categories(terms_sheet_raw, "terms_sheet") == {ErrorCategory.MISSING_FIELD}


def test_bad_email_is_format(agreement_raw) -> None:
    agreement_raw["client"]["email"] = "d.ruiz at harbor"
    assert _categories(agreement_raw) == {ErrorCategory.FORMAT_VIOLATION}


def test_short_phone_is_format(agreement_raw) -> None:
    agreement_raw["consultant"]["phone"] = "555-0101"
    assert _categories(agreement_raw) == {ErrorCategory.FORMAT_VIOLATION}


@pytest.mark.parametrize("bad", ["01/04/2027", "Jan 4 2027", 1799020800])
def test_non_iso_dates_are_format(agreement_raw, bad) -> None:
    agreement_raw["schedule"]["commencement_date"] = bad
    assert _categories(agreement_raw) == {ErrorCategory.FORMAT_VIOLATION}


def test_retainage_out_of_range_is_format(agreement_raw) -> None:
    agreement_raw["fees"]["retainage_percent"] = 12.5
    assert _categories(agreement_raw) == {ErrorCategory.FORMAT_VIOLATION}


def test_period_out_of_range_is_format(terms_sheet_raw) -> None:
    terms_sheet_raw["requirements"]["performance_period_months"] = 72
    assert _categories(terms_sheet_raw, "terms_sheet") == {ErrorCategory.FORMAT_VIOLATION}


def test_wrong_types_are_type_mismatch(agreement_raw) -> None:
    agreement_raw["fees"]["fee_amount_usd"] = "about half a million"
    agreement_raw["clauses"][0]["obligation"] = "expert"
    assert _categories(agreement_raw) == {ErrorCategory.TYPE_MISMATCH}


def test_completion_before_commencement_is_logical(agreement_raw) -> None:
    agreement_raw["schedule"]["completion_date"] = "2026-12-01"
    agreement_raw["schedule"]["milestones"] = []
    assert _categories(agreement_raw) == {ErrorCategory.LOGICAL_INCONSISTENCY}


def test_milestone_outside_period_is_logical(agreement_raw) -> None:
    agreement_raw["schedule"]["milestones"][0]["due_date"] = "2029-01-01"
    assert _categories(agreement_raw) == {ErrorCategory.LOGICAL_INCONSISTENCY}


def test_duplicate_heading_is_logical(agreement_raw) -> None:
    agreement_raw["clauses"][1]["heading"] = agreement_raw["clauses"][0]["heading"]
    assert _categories(agreement_raw) == {ErrorCategory.LOGICAL_INCONSISTENCY}


def test_error_paths_are_dotted(agreement_raw) -> None:
    agreement_raw["schedule"]["milestones"][0]["due_date"] = "not a date"
    outcome = validate_record(agreement_raw, "agreement")
    assert outcome.errors[0].field_path == "schedule.milestones[].due_date"


def test_invalid_json_text() -> None:
    outcome = validate_record("{not json", "agreement")
    assert not outcome.valid and outcome.errors[0].error_type == "json_invalid"


def test_failure_modes_summary(agreement_raw) -> None:
    good = validate_record(agreement_raw, "agreement")
    agreement_raw["client"]["email"] = "nope"
    bad = validate_record(agreement_raw, "agreement")
    report = failure_modes([good, bad])
    assert report["validation_rate"] == 0.5
    assert report["errors_by_category"] == {"format_violation": 1}
    assert report["errors_by_field_and_category"][0]["field"] == "client.email"
