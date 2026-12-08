from __future__ import annotations

from collections import Counter

from mp2.plan import TARGET_BANDS, plan_agreements, plan_terms_sheets
from mp2.schemas import FIT_BANDS, DraftingStyle, FitLevel
from mp2.taxonomy import CLAUSE_TYPES, jaccard


def _plans(seed: int = 20261208):
    sheets = plan_terms_sheets(50, seed)
    return sheets, plan_agreements(sheets, (5, 10), seed)


def test_volume_meets_course_minimum() -> None:
    sheets, agreements = _plans()
    assert len(sheets) == 50
    assert len(agreements) >= 250
    per_sheet = Counter(a.terms_sheet_index for a in agreements)
    assert all(5 <= n <= 10 for n in per_sheet.values())


def test_every_fit_level_and_style_has_at_least_15_percent() -> None:
    _, agreements = _plans()
    total = len(agreements)
    for counter in (Counter(a.fit_level for a in agreements),
                    Counter(a.drafting_style for a in agreements)):
        assert all(n / total >= 0.15 for n in counter.values())
    assert set(Counter(a.fit_level for a in agreements)) == set(FitLevel)
    assert set(Counter(a.drafting_style for a in agreements)) == set(DraftingStyle)


def test_planned_overlap_lands_in_course_band() -> None:
    sheets, agreements = _plans()
    for a in agreements:
        sheet = sheets[a.terms_sheet_index]
        asked = set(sheet.required_clauses + sheet.preferred_clauses)
        overlap = jaccard(set(a.include_clauses), asked)
        assert abs(overlap - a.target_overlap) < 1e-9
        low, high = FIT_BANDS[a.fit_level]
        assert low <= overlap < high, (a.fit_level, overlap)
        t_low, t_high = TARGET_BANDS[a.fit_level]
        assert t_low <= overlap <= t_high


def test_clause_types_are_canonical_and_unique() -> None:
    sheets, agreements = _plans()
    for s in sheets:
        clauses = s.required_clauses + s.preferred_clauses
        assert len(clauses) == len(set(clauses))
        assert all(c in CLAUSE_TYPES for c in clauses)
    for a in agreements:
        assert len(a.include_clauses) == len(set(a.include_clauses))
        assert len(a.include_clauses) >= 5
        assert all(c in CLAUSE_TYPES for c in a.include_clauses)


def test_core_gaps_grow_as_fit_falls() -> None:
    _, agreements = _plans()
    missing = {f: [] for f in FitLevel}
    for a in agreements:
        missing[a.fit_level].append(len(a.omitted_core) > 0)
    rate = {f: sum(v) / len(v) for f, v in missing.items()}
    assert rate[FitLevel.EXCELLENT] == 0.0
    assert rate[FitLevel.EXCELLENT] < rate[FitLevel.PARTIAL] < rate[FitLevel.MISMATCH]


def test_risk_offset_survives_the_scale_ends() -> None:
    sheets, agreements = _plans()
    for a in agreements:
        gap = abs(int(a.risk_level) - int(sheets[a.terms_sheet_index].risk_level))
        if a.fit_level is FitLevel.EXCELLENT:
            assert gap == 0
        if a.fit_level is FitLevel.MISMATCH:
            assert gap >= 2          # always a seniority-style mismatch (> 1 level)


def test_niche_share_and_determinism() -> None:
    sheets, agreements = _plans()
    assert 0.15 <= sum(s.is_niche_project for s in sheets) / len(sheets) <= 0.25
    sheets2, agreements2 = _plans()
    assert [a.to_dict() for a in agreements] == [a.to_dict() for a in agreements2]
    assert [s.to_dict() for s in sheets] == [s.to_dict() for s in sheets2]
