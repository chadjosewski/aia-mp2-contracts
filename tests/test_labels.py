from __future__ import annotations

from pathlib import Path

import pytest

from mp2.labels import label_pair, load_thresholds
from mp2.schemas import Agreement, TermsSheet

ROOT = Path(__file__).resolve().parents[1]
CFG = load_thresholds(ROOT / "config/labels_v2.toml")
PAIR = {"pair_id": "p1", "terms_sheet_trace_id": "ts-0001", "agreement_trace_id": "ag-0001",
        "fit_level": "partial", "drafting_style": "public_agency_form",
        "is_niche_project": False}


def _label(ts_raw, ag_raw):
    return label_pair(TermsSheet.model_validate(ts_raw), Agreement.model_validate(ag_raw),
                      PAIR, CFG)


def _clause(heading: str, text: str = "The consultant performs this as agreed in writing.",
            obligation: str = "standard") -> dict:
    return {"heading": heading, "text": text, "obligation": obligation}


def test_fixture_pair(terms_sheet_raw, agreement_raw) -> None:
    lab = _label(terms_sheet_raw, agreement_raw)
    # agreement has standard_of_care, limitation_of_liability; asked 6 clauses
    assert lab.clause_overlap == pytest.approx(2 / 6, abs=1e-4)
    assert lab.flags["low_overlap"] is True
    assert lab.flags["missing_core_clauses"] is True
    assert lab.evidence["missing_core"] == ["Professional Liability Insurance"]
    assert lab.flags["insurance_shortfall"] is False
    assert lab.flags["risk_mismatch"] is False
    assert lab.flags["implausible_commitment"] is False
    assert lab.flags["vague_language"] is False


def test_complete_agreement_has_no_overlap_flags(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["clauses"] = [_clause(h) for h in terms_sheet_raw["requirements"]
                                ["required_clauses"] + ["Dispute Resolution"]]
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.clause_overlap == 1.0
    assert not lab.flags["low_overlap"] and not lab.flags["missing_core_clauses"]


def test_insurance_shortfall_and_risk_mismatch(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["insurance"]["professional_liability_usd"] = 750_000   # 0.375 of 2M
    agreement_raw["risk_level"] = 3                                       # owner wants 1
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.flags["insurance_shortfall"] and lab.flags["risk_mismatch"]
    agreement_raw["insurance"]["professional_liability_usd"] = 1_000_000  # exactly 0.5
    agreement_raw["risk_level"] = 2                                       # gap of 1
    lab = _label(terms_sheet_raw, agreement_raw)
    assert not lab.flags["insurance_shortfall"] and not lab.flags["risk_mismatch"]


def test_implausible_by_guarantee_phrase(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["clauses"].append(_clause(
        "Warranty", "The consultant warrants that the design is fit for every purpose."))
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.flags["implausible_commitment"]
    assert "fit for every" in lab.evidence["guarantee_phrases"]


def test_implausible_by_absolute_obligations(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["clauses"] = [_clause(h, obligation="absolute")
                                for h in ("Indemnification", "Schedule", "Confidentiality")]
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.flags["implausible_commitment"]
    assert len(lab.evidence["absolute_clauses"]) == 3


def test_implausible_by_licence_timeline(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["licensure"][0]["issued_date"] = "2027-06-01"   # after commencement
    agreement_raw["licensure"][0]["expires_date"] = "2029-06-01"
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.flags["implausible_commitment"] and lab.evidence["timeline"]


def test_vague_by_phrases_and_repetition(terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["clauses"][0]["text"] = (
        "Using best efforts and industry best practices, including but not limited to any and "
        "all tasks, to the owner's sole satisfaction.")
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.flags["vague_language"]
    assert len(lab.evidence["vague_phrases"]) >= 5

    agreement_raw["clauses"][0]["text"] = "The services are performed as agreed in writing."
    agreement_raw["summary"] = ("Seamless delivery, seamless coordination and seamless "
                                "handover for the bridge.")
    lab = _label(terms_sheet_raw, agreement_raw)
    assert lab.flags["vague_language"] and lab.evidence["repeated_words"] == ["seamless"]
