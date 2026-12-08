"""Clause taxonomy for engineering professional-services agreements.

The clause types are the project's own wording. They were cross-checked against two
open references: the architect-engineer and construction clauses of the US Federal
Acquisition Regulation (a US government work, public domain) and the clause category
list of the Contract Understanding Atticus Dataset (CUAD, The Atticus Project,
CC BY 4.0). No clause text from either is used, and no commercial standard form is
copied.

`normalize_clause` plays the part of the course's skill normalization: different
spellings of one clause ("Limitation of Liability", "Article 9 - LoL", "liability cap
clause") must count as one item, or the Jaccard overlap is artificially low.
"""

from __future__ import annotations

import re

# canonical type -> aliases (lowercase, already stripped of numbering and suffix words)
CLAUSE_TYPES: dict[str, tuple[str, ...]] = {
    "scope_of_services": ("scope", "scope of work", "basic services", "services"),
    "additional_services": ("changes in scope", "change orders", "extra services", "changes"),
    "standard_of_care": ("standard of care", "professional standard", "duty of care"),
    "compensation": ("fee", "fees", "compensation", "contract price", "consideration"),
    "payment_terms": ("payment", "invoicing", "billing", "payment terms"),
    "schedule_of_performance": ("schedule", "time of performance", "period of performance",
                                "time for completion", "milestones"),
    "limitation_of_liability": ("lol", "liability cap", "limitation of liability",
                                "limit of liability", "cap on liability"),
    "indemnification": ("indemnity", "indemnification", "hold harmless", "defense and indemnity"),
    "professional_liability_insurance": ("professional liability", "errors and omissions",
                                         "e&o insurance", "professional indemnity insurance"),
    "general_insurance": ("insurance", "general liability", "commercial general liability",
                          "insurance requirements"),
    "consequential_damages_waiver": ("consequential damages", "waiver of consequential damages",
                                     "mutual waiver"),
    "ownership_of_documents": ("instruments of service", "ownership of documents",
                               "work product", "intellectual property", "ip"),
    "confidentiality": ("confidential information", "non-disclosure", "nda", "confidentiality"),
    "data_use": ("data use", "data protection", "use of data", "ai and data use"),
    "termination_for_convenience": ("termination for convenience", "convenience termination"),
    "termination_for_cause": ("termination for cause", "default", "termination for default"),
    "suspension": ("suspension", "suspension of services", "stop work"),
    "dispute_resolution": ("disputes", "dispute resolution", "mediation", "arbitration"),
    "governing_law": ("governing law", "choice of law", "applicable law", "jurisdiction"),
    "force_majeure": ("force majeure", "excusable delay", "delays beyond control"),
    "assignment": ("assignment", "successors and assigns", "no assignment"),
    "subconsultants": ("subconsultants", "subcontractors", "subcontracting"),
    "construction_phase_services": ("construction administration", "construction phase",
                                    "site observation", "construction phase services"),
    "hazardous_materials": ("hazardous materials", "hazardous substances", "environmental"),
    "certifications": ("certifications", "certificates", "signed certifications"),
    "record_retention": ("records", "audit", "record retention", "audit rights"),
    "third_party_beneficiaries": ("third party beneficiaries", "no third party beneficiaries"),
    "warranty": ("warranty", "guarantee", "warranties", "fitness for purpose"),
}

# Words that name the container, not the clause: stripped before matching.
_SUFFIX_WORDS = ("clause", "clauses", "provision", "provisions", "section", "article",
                 "terms", "term", "requirements", "requirement")
# Leading numbering: "9", "9.2", "Article 9", "Section 4.1 -", "IV." or "(c)". A Roman
# numeral or letter counts only when a "." or ")" follows, so words such as "indemnity"
# or "civil" are never cut.
_NUMBERING = re.compile(
    r"^\s*(?:(?:article|section|clause|§)\s*)?"
    r"(?:\d+(?:\.\d+)*[\s.:)\-–—]*|\(?[ivxlc]+[.)]|\(?[a-z][.)])\s*",
    re.IGNORECASE,
)

_ALIAS_INDEX: dict[str, str] = {}
for _canonical, _aliases in CLAUSE_TYPES.items():
    _ALIAS_INDEX[_canonical.replace("_", " ")] = _canonical
    for _alias in _aliases:
        _ALIAS_INDEX.setdefault(_alias, _canonical)


def _clean(text: str) -> str:
    text = text.strip().lower()
    text = _NUMBERING.sub("", text)
    text = text.replace("_", " ")
    text = re.sub(r"[^\w&\s-]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" -")
    words = text.split()
    while words and words[-1] in _SUFFIX_WORDS:
        words.pop()
    while words and words[0] in _SUFFIX_WORDS:
        words.pop(0)
    return " ".join(words)


def normalize_clause(name: str) -> str | None:
    """Return the canonical clause type for a heading, or None when nothing matches.

    Exact alias matches win; otherwise the longest alias contained in the heading is used,
    so "Limitation of Liability and Indemnity" resolves to limitation_of_liability rather
    than to the shorter "indemnity".
    """
    cleaned = _clean(name)
    if not cleaned:
        return None
    if cleaned in _ALIAS_INDEX:
        return _ALIAS_INDEX[cleaned]
    best: tuple[int, str] | None = None
    for alias, canonical in _ALIAS_INDEX.items():
        longer = best is None or len(alias) > best[0]
        if longer and re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", cleaned):
            best = (len(alias), canonical)
    return best[1] if best else None


def normalize_set(names: list[str]) -> set[str]:
    """Canonical clause types for a list of headings; unmatched headings are dropped."""
    return {c for c in (normalize_clause(n) for n in names) if c is not None}


def jaccard(a: set[str], b: set[str]) -> float:
    """|A ∩ B| / |A ∪ B|, with two empty sets counted as 0.0 overlap."""
    union = a | b
    return len(a & b) / len(union) if union else 0.0
