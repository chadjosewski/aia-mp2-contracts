from __future__ import annotations

import pytest

from mp2.taxonomy import jaccard, normalize_clause, normalize_set


@pytest.mark.parametrize(
    ("heading", "expected"),
    [
        ("Limitation of Liability", "limitation_of_liability"),
        ("Article 9 - LoL", "limitation_of_liability"),
        ("9.2 Liability Cap Clause", "limitation_of_liability"),
        ("Limitation of Liability and Indemnity", "limitation_of_liability"),
        ("INDEMNIFICATION", "indemnification"),
        ("Hold Harmless Provisions", "indemnification"),
        ("Section 12: Errors and Omissions Insurance", "professional_liability_insurance"),
        ("Commercial General Liability", "general_insurance"),
        ("IV. Instruments of Service", "ownership_of_documents"),
        ("(c) Termination for Convenience", "termination_for_convenience"),
        ("Payment Terms", "payment_terms"),
        ("Construction Phase Services", "construction_phase_services"),
        ("standard_of_care", "standard_of_care"),
        ("Civil works schedule", "schedule_of_performance"),
    ],
)
def test_normalize_clause(heading: str, expected: str) -> None:
    assert normalize_clause(heading) == expected


def test_numbering_does_not_cut_words() -> None:
    # A leading Roman-numeral letter is numbering only when "." or ")" follows.
    assert normalize_clause("indemnity") == "indemnification"
    assert normalize_clause("ip") == "ownership_of_documents"


def test_unknown_heading_is_none() -> None:
    assert normalize_clause("Lunch arrangements") is None
    assert normalize_clause("  ") is None


def test_jaccard_matches_course_example_shape() -> None:
    resume = normalize_set(["Standard of Care", "LoL", "Indemnity", "Payment"])
    job = normalize_set(["standard of care", "limitation of liability", "insurance", "suspension"])
    # intersection {standard_of_care, limitation_of_liability}; union of 6
    assert jaccard(resume, job) == pytest.approx(2 / 6)


def test_jaccard_empty_sets() -> None:
    assert jaccard(set(), set()) == 0.0
