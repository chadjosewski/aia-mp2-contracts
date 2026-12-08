"""Seeded plans for what each generated record must contain.

The model writes the text; the plan decides the facts that make a record a given fit:
which required clauses an agreement includes or leaves out, which extras it adds, its
insurance limit against the required minimum, its risk level against the owner's, and
whether it is drafted with an implausible commitment or vague language. This is how the
fit levels are controlled rather than hoped for, with gaps that are deliberate but not
obvious. The labeler later measures what the model actually wrote.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field

from mp2.catalog import CORE_POOL, EXTRA_POOL, NICHE_PROJECTS, STANDARD_PROJECTS, SUPPORT_POOL
from mp2.schemas import DraftingStyle, FitLevel, OrgSize, RiskLevel

# Target overlap inside each course band, kept clear of the band edges.
TARGET_BANDS: dict[FitLevel, tuple[float, float]] = {
    FitLevel.EXCELLENT: (0.82, 1.00),
    FitLevel.GOOD: (0.63, 0.77),
    FitLevel.PARTIAL: (0.43, 0.57),
    FitLevel.POOR: (0.23, 0.37),
    FitLevel.MISMATCH: (0.05, 0.17),
}

MIN_CLAUSES = 5          # an agreement shorter than this would not be plausible
MAX_EXTRAS = 8
NICHE_SHARE = 0.2

# (low, high) ratio of the agreement's professional liability limit to the required minimum
_INSURANCE_RATIO: dict[FitLevel, tuple[float, float]] = {
    FitLevel.EXCELLENT: (1.0, 1.5),
    FitLevel.GOOD: (0.8, 1.25),
    FitLevel.PARTIAL: (0.5, 1.0),
    FitLevel.POOR: (0.3, 0.9),
    FitLevel.MISMATCH: (0.2, 0.6),
}
# risk-level offset from the owner's level -> weight
_RISK_OFFSET: dict[FitLevel, dict[int, float]] = {
    FitLevel.EXCELLENT: {0: 1.0},
    FitLevel.GOOD: {0: 0.7, 1: 0.3},
    FitLevel.PARTIAL: {0: 0.3, 1: 0.6, 2: 0.1},
    FitLevel.POOR: {1: 0.5, 2: 0.5},
    FitLevel.MISMATCH: {2: 0.6, 3: 0.4},
}
# number of the three core clauses kept -> weight
_CORE_KEPT: dict[FitLevel, dict[int, float]] = {
    FitLevel.EXCELLENT: {3: 1.0},
    FitLevel.GOOD: {3: 0.85, 2: 0.15},
    FitLevel.PARTIAL: {3: 0.4, 2: 0.6},
    FitLevel.POOR: {2: 0.4, 1: 0.6},
    FitLevel.MISMATCH: {1: 0.5, 0: 0.5},
}
_FLAW_PROBABILITY: dict[FitLevel, float] = {
    FitLevel.EXCELLENT: 0.05,
    FitLevel.GOOD: 0.10,
    FitLevel.PARTIAL: 0.20,
    FitLevel.POOR: 0.30,
    FitLevel.MISMATCH: 0.35,
}


def _weighted(rng: random.Random, weights: dict[int, float]) -> int:
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


def _round_usd(value: float, step: int = 250_000) -> int:
    return max(step, round(value / step) * step)


@dataclass
class TermsSheetPlan:
    index: int
    project_type: str
    discipline: str
    sector: str
    owner_size: OrgSize
    is_niche_project: bool
    required_clauses: list[str]           # canonical types, priority order; first 3 are core
    preferred_clauses: list[str]
    professional_liability_min_usd: int
    general_liability_min_usd: int
    performance_period_months: int
    risk_level: RiskLevel

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgreementPlan:
    terms_sheet_index: int
    index: int
    fit_level: FitLevel
    drafting_style: DraftingStyle
    target_overlap: float                 # Jaccard the clause choice achieves on paper
    include_clauses: list[str]            # canonical types the agreement must contain
    omitted_core: list[str]               # core clauses deliberately left out
    extra_clauses: list[str]              # included types the terms sheet did not ask for
    professional_liability_usd: int
    risk_level: RiskLevel
    implausible_commitment: bool          # plant a hallucination-style flaw
    vague_drafting: bool                  # plant an awkward-language flaw
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def plan_terms_sheets(count: int, seed: int) -> list[TermsSheetPlan]:
    rng = random.Random(f"terms:{seed}")
    niche_count = max(1, round(count * NICHE_SHARE))
    niche_flags = [True] * niche_count + [False] * (count - niche_count)
    rng.shuffle(niche_flags)
    standard = list(STANDARD_PROJECTS.items())
    niche = list(NICHE_PROJECTS.items())
    rng.shuffle(standard)
    rng.shuffle(niche)
    plans: list[TermsSheetPlan] = []
    for i, is_niche in enumerate(niche_flags):
        pool = niche if is_niche else standard
        project_type, (discipline, sector) = pool[i % len(pool)]
        core = rng.sample(CORE_POOL, 3)
        support = rng.sample(
            [c for c in CORE_POOL + SUPPORT_POOL if c not in core], rng.randint(3, 6)
        )
        preferred = rng.sample(
            [c for c in SUPPORT_POOL if c not in core and c not in support], rng.randint(1, 3)
        )
        pl_min = rng.choice([1_000_000, 2_000_000, 3_000_000, 5_000_000])
        if is_niche:
            pl_min *= 2
        plans.append(
            TermsSheetPlan(
                index=i,
                project_type=project_type,
                discipline=discipline,
                sector=sector,
                owner_size=rng.choice(list(OrgSize)),
                is_niche_project=is_niche,
                required_clauses=core + support,
                preferred_clauses=preferred,
                professional_liability_min_usd=pl_min,
                general_liability_min_usd=rng.choice([1_000_000, 2_000_000]),
                performance_period_months=rng.randint(4, 36),
                risk_level=RiskLevel(_weighted(rng, {0: 0.15, 1: 0.4, 2: 0.3, 3: 0.15})),
            )
        )
    return plans


def _clause_counts(
    rng: random.Random, fit: FitLevel, asked: int
) -> tuple[int, int, float]:
    """Choose k clauses from the asked set and e extras so k / (asked + e) is in band."""
    low, high = TARGET_BANDS[fit]
    options: list[tuple[int, int, float]] = []
    for extras in range(MAX_EXTRAS + 1):
        for kept in range(1, asked + 1):
            overlap = kept / (asked + extras)
            if low <= overlap <= high and kept + extras >= MIN_CLAUSES:
                options.append((kept, extras, overlap))
    if not options:
        raise ValueError(f"no clause count reaches the {fit.value} band for {asked} asked")
    # good fits prefer few extras, poor fits take whatever reaches the band
    if fit in (FitLevel.EXCELLENT, FitLevel.GOOD):
        fewest = min(e for _, e, _ in options)
        options = [o for o in options if o[1] <= fewest + 1]
    return rng.choice(options)


def plan_agreement(
    sheet: TermsSheetPlan, index: int, fit: FitLevel, style: DraftingStyle, seed: int
) -> AgreementPlan:
    rng = random.Random(f"agreement:{seed}:{sheet.index}:{index}")
    asked = sheet.required_clauses + sheet.preferred_clauses
    kept, extras_n, overlap = _clause_counts(rng, fit, len(asked))

    core = sheet.required_clauses[:3]
    core_kept_n = min(_weighted(rng, _CORE_KEPT[fit]), kept)
    core_kept = rng.sample(core, core_kept_n)
    others = [c for c in asked if c not in core]
    rng.shuffle(others)
    fill = others[: kept - core_kept_n]
    if len(fill) < kept - core_kept_n:          # not enough non-core clauses: keep more core
        spare = [c for c in core if c not in core_kept]
        core_kept += spare[: kept - core_kept_n - len(fill)]
    included = core_kept + fill
    extras_pool = [c for c in EXTRA_POOL if c not in asked]
    extras = rng.sample(extras_pool, min(extras_n, len(extras_pool)))

    low, high = _INSURANCE_RATIO[fit]
    pl = _round_usd(sheet.professional_liability_min_usd * rng.uniform(low, high))
    size = _weighted(rng, _RISK_OFFSET[fit])
    owner = int(sheet.risk_level)
    direction = rng.choice([-1, 1])
    if not 0 <= owner + direction * size <= 4:   # off the scale: go the other way
        direction = -direction
    risk = min(4, max(0, owner + direction * size))
    flaw_p = _FLAW_PROBABILITY[fit]

    plan = AgreementPlan(
        terms_sheet_index=sheet.index,
        index=index,
        fit_level=fit,
        drafting_style=style,
        target_overlap=len(included) / (len(asked) + len(extras)),
        include_clauses=included + extras,
        omitted_core=[c for c in core if c not in core_kept],
        extra_clauses=extras,
        professional_liability_usd=pl,
        risk_level=RiskLevel(risk),
        implausible_commitment=rng.random() < flaw_p,
        vague_drafting=rng.random() < flaw_p,
    )
    rng.shuffle(plan.include_clauses)
    if abs(plan.target_overlap - overlap) > 1e-9:
        plan.notes.append(f"overlap {plan.target_overlap} differs from chosen {overlap:.4f}")
    return plan


def plan_agreements(
    sheets: list[TermsSheetPlan], per_sheet: tuple[int, int], seed: int
) -> list[AgreementPlan]:
    """5-10 agreements per sheet, with fit levels and styles spread evenly and independently."""
    rng = random.Random(f"spread:{seed}")
    counts = [rng.randint(per_sheet[0], per_sheet[1]) for _ in sheets]
    total = sum(counts)
    fits = [list(FitLevel)[i % len(FitLevel)] for i in range(total)]
    styles = [list(DraftingStyle)[i % len(DraftingStyle)] for i in range(total)]
    rng.shuffle(fits)
    rng.shuffle(styles)
    plans: list[AgreementPlan] = []
    slot = 0
    for sheet, n in zip(sheets, counts, strict=True):
        for j in range(n):
            plans.append(plan_agreement(sheet, j, fits[slot], styles[slot], seed))
            slot += 1
    return plans
