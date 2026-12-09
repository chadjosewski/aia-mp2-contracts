"""Stage 3: the six failure labels for each review pair.

Each label is a rule over the validated terms sheet and agreement, so any flag can be
explained by pointing at the fields and phrases that set it (`evidence`).

| Course failure mode   | Label here             |
| --------------------- | ---------------------- |
| Skills overlap        | clause_overlap (value) and low_overlap (flag) |
| Experience mismatch   | insurance_shortfall    |
| Seniority mismatch    | risk_mismatch          |
| Missing core skills   | missing_core_clauses   |
| Hallucinated skills   | implausible_commitment |
| Awkward language      | vague_language         |
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mp2.schemas import Agreement, ObligationStrength, TermsSheet
from mp2.taxonomy import jaccard, normalize_clause, normalize_set

FLAGS = (
    "low_overlap",
    "insurance_shortfall",
    "risk_mismatch",
    "missing_core_clauses",
    "implausible_commitment",
    "vague_language",
)

_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "shall", "will", "from", "under", "such",
    "all", "any", "its", "their", "which", "other", "each", "into", "have", "been", "being",
    "consultant", "client", "owner", "agreement", "services", "project", "these", "those",
}


def load_thresholds(path: Path = Path("config/labels_v3.toml")) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


@dataclass
class PairLabels:
    pair_id: str
    terms_sheet_trace_id: str
    agreement_trace_id: str
    fit_level: str
    drafting_style: str
    is_niche_project: bool
    clause_overlap: float
    insurance_ratio: float
    risk_gap: int
    agreement_risk_level: int
    flags: dict[str, bool]
    evidence: dict[str, Any] = field(default_factory=dict)

    @property
    def any_failure(self) -> bool:
        return any(self.flags.values())


def _text(agreement: Agreement) -> str:
    return " ".join([agreement.summary] + [c.text for c in agreement.clauses]).lower()


_NEGATIONS = {"not", "no", "never", "nor", "without", "neither", "cannot"}


def _phrase_hits(text: str, phrases: list[str], skip_negated: bool = False) -> list[str]:
    """Every occurrence of each phrase. With skip_negated, an occurrence is ignored when a
    negation stands in the four words before it ("does not constitute a guarantee")."""
    hits = []
    for p in phrases:
        for m in re.finditer(rf"(?<!\w){re.escape(p.lower())}(?!\w)", text):
            if skip_negated:
                before = re.findall(r"[a-z']+", text[max(0, m.start() - 60):m.start()])[-4:]
                if _NEGATIONS & set(before):
                    continue
            hits.append(p)
    return hits


def _repeated_words(
    text: str, times: int, window: int, exclude: frozenset[str] = frozenset()
) -> list[str]:
    words = [w for w in re.findall(r"[a-z][a-z-]+", text.lower())
             if len(w) > 4 and w not in _STOPWORDS and w not in exclude]
    found: set[str] = set()
    for i in range(len(words)):
        span = words[i:i + window]
        for w in set(span):
            if span.count(w) >= times:
                found.add(w)
    return sorted(found)


def implausible(agreement: Agreement, cfg: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    n = len(agreement.clauses)
    absolute = [c.heading for c in agreement.clauses
                if c.obligation is ObligationStrength.ABSOLUTE]
    phrases = _phrase_hits(_text(agreement), cfg["guarantee_phrases"], skip_negated=True)
    timeline: list[str] = []
    start = agreement.schedule.commencement_date
    for lic in agreement.licensure:
        if lic.issued_date > start:
            timeline.append(f"licence '{lic.credential}' issued after commencement")
        if lic.expires_date and lic.expires_date < start:
            timeline.append(f"licence '{lic.credential}' expired before the work starts")
    fired = (
        len(absolute) >= cfg["absolute_obligations_at_least"]
        or (n and len(absolute) / n >= cfg["absolute_share_at_least"])
        or len(phrases) >= cfg["guarantee_phrases_at_least"]
        or bool(timeline)
    )
    return bool(fired), {"absolute_clauses": absolute, "guarantee_phrases": phrases,
                         "timeline": timeline}


def vague(agreement: Agreement, cfg: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    phrases = _phrase_hits(_text(agreement), cfg["phrases"])
    exclude: frozenset[str] = frozenset()
    if cfg.get("exclude_party_names"):      # labels_v3 on
        names = f"{agreement.client.organization} {agreement.consultant.organization}"
        exclude = frozenset(re.findall(r"[a-z][a-z-]+", names.lower())) | frozenset(
            cfg.get("role_words", []))
    repeats = _repeated_words(agreement.summary, cfg["repeat_word_times"],
                              cfg["repeat_window_words"], exclude)
    fired = len(phrases) >= cfg["phrases_at_least"] or bool(repeats)
    return fired, {"vague_phrases": phrases, "repeated_words": repeats}


def label_pair(
    sheet: TermsSheet, agreement: Agreement, pair: dict[str, Any], cfg: dict[str, Any]
) -> PairLabels:
    req = sheet.requirements
    asked = normalize_set(req.required_clauses + req.preferred_clauses)
    wrote = normalize_set([c.heading for c in agreement.clauses])
    overlap = jaccard(wrote, asked)

    core_names = req.required_clauses[:3]
    core = [normalize_clause(c) for c in core_names]
    missing_core = [name for name, c in zip(core_names, core, strict=True)
                    if c is None or c not in wrote]

    ratio = agreement.insurance.professional_liability_usd / req.professional_liability_min_usd
    gap = abs(int(agreement.risk_level) - int(req.risk_level))
    imp, imp_ev = implausible(agreement, cfg["implausible"])
    vag, vag_ev = vague(agreement, cfg["vague"])

    flags = {
        "low_overlap": overlap < cfg["overlap"]["low_overlap_below"],
        "insurance_shortfall": ratio < cfg["insurance"]["shortfall_ratio_below"],
        "risk_mismatch": gap > cfg["risk"]["max_level_gap"],
        "missing_core_clauses": bool(missing_core),
        "implausible_commitment": imp,
        "vague_language": vag,
    }
    return PairLabels(
        pair_id=pair["pair_id"],
        terms_sheet_trace_id=pair["terms_sheet_trace_id"],
        agreement_trace_id=pair["agreement_trace_id"],
        fit_level=pair["fit_level"],
        drafting_style=pair["drafting_style"],
        is_niche_project=pair["is_niche_project"],
        clause_overlap=round(overlap, 4),
        insurance_ratio=round(ratio, 4),
        risk_gap=gap,
        agreement_risk_level=int(agreement.risk_level),
        flags=flags,
        evidence={
            "asked_clauses": sorted(asked),
            "agreement_clauses": sorted(wrote),
            "missing_core": missing_core,
            "unrecognised_headings": [c.heading for c in agreement.clauses
                                      if normalize_clause(c.heading) is None],
            **imp_ev,
            **vag_ev,
        },
    )
