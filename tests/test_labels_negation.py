from __future__ import annotations

from pathlib import Path

from mp2.labels import _phrase_hits, label_pair, load_thresholds
from mp2.schemas import Agreement, TermsSheet

ROOT = Path(__file__).resolve().parents[1]
V2 = load_thresholds(ROOT / "config/labels_v2.toml")
PAIR = {"pair_id": "p1", "terms_sheet_trace_id": "ts-0001", "agreement_trace_id": "ag-0001",
        "fit_level": "good", "drafting_style": "msa_task_order", "is_niche_project": False}


def test_negated_guarantee_is_ignored() -> None:
    text = "this obligation does not constitute a guarantee of specific outcomes."
    assert _phrase_hits(text, ["guarantee"], skip_negated=True) == []
    assert _phrase_hits(text, ["guarantee"]) == ["guarantee"]
    assert _phrase_hits("we guarantee the cost.", ["guarantee"], skip_negated=True) == [
        "guarantee"]


def test_standard_of_care_warranty_is_not_implausible(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["clauses"][0]["text"] = (
        "The Consultant warrants that the services shall be performed with the degree of skill "
        "and care ordinarily exercised by members of the same profession.")
    lab = label_pair(TermsSheet.model_validate(terms_sheet_raw),
                     Agreement.model_validate(agreement_raw), PAIR, V2)
    assert lab.flags["implausible_commitment"] is False
