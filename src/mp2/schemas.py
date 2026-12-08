"""Pydantic schemas for the contract-review data.

Mapping to the course's resume coach (recorded in README.md):

- TermsSheet  <- JobDescription: what an owner's request for proposal requires of the
  professional-services agreement.
- Agreement   <- Resume: a consultant's draft agreement answering one terms sheet.
- ReviewPair  <- ResumePair.

The validation rules mirror the course's: contact email and phone format, ISO dates,
a bounded percentage in place of GPA (retainage, 0-10 %), a bounded duration in place of
years of experience (performance period, 1-60 months), and completion after commencement.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from enum import Enum, IntEnum
from typing import Annotated
from uuid import uuid4

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


class FitLevel(str, Enum):
    """How well an agreement answers its terms sheet, by required-clause overlap."""

    EXCELLENT = "excellent"   # 80 %+
    GOOD = "good"             # 60-80 %
    PARTIAL = "partial"       # 40-60 %
    POOR = "poor"             # 20-40 %
    MISMATCH = "mismatch"     # under 20 %


FIT_BANDS: dict[FitLevel, tuple[float, float]] = {
    FitLevel.EXCELLENT: (0.80, 1.01),
    FitLevel.GOOD: (0.60, 0.80),
    FitLevel.PARTIAL: (0.40, 0.60),
    FitLevel.POOR: (0.20, 0.40),
    FitLevel.MISMATCH: (0.00, 0.20),
}


class DraftingStyle(str, Enum):
    """The five prompt templates: drafting styles in place of resume writing styles."""

    PUBLIC_AGENCY_FORM = "public_agency_form"            # formal, clause-numbered, statutory
    SHORT_FORM_LETTER = "short_form_letter"              # plain-language letter agreement
    DESIGN_BUILD_SUBCONSULTANT = "design_build_subconsultant"  # technical, flow-down heavy
    MSA_TASK_ORDER = "msa_task_order"                    # master terms plus metrics-driven task order
    INTERNATIONAL_STYLE = "international_style"          # different vocabulary for the same terms


class RiskLevel(IntEnum):
    """Risk carried by the consultant, in place of the course's seniority ladder.

    A difference of more than one level between terms sheet and agreement is a mismatch.
    """

    MINIMAL = 0    # negligence-based duties, liability capped at the fee, mutual waivers
    BALANCED = 1   # negligence-based, cap at insurance limits
    ELEVATED = 2   # intermediate indemnity, cap above insurance limits
    HIGH = 3       # broad defence duties, uncapped for some claims
    SEVERE = 4     # broad-form indemnity, no cap, warranties of result


class ObligationStrength(str, Enum):
    """How hard a clause binds the consultant, in place of skill proficiency."""

    ADVISORY = "advisory"      # "will advise", "may recommend"
    STANDARD = "standard"      # performs to the professional standard of care
    STRICT = "strict"          # specific measurable commitments
    ABSOLUTE = "absolute"      # guarantees, warranties of result, "shall ensure"


class OrgSize(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    PUBLIC_AGENCY = "public_agency"


class FeeType(str, Enum):
    LUMP_SUM = "lump_sum"
    TIME_AND_MATERIALS = "time_and_materials"
    COST_PLUS_FIXED_FEE = "cost_plus_fixed_fee"
    PERCENT_OF_CONSTRUCTION = "percent_of_construction"


def _new_trace_id() -> str:
    return uuid4().hex


def _now() -> datetime:
    return datetime.now(UTC)


NonEmpty = Annotated[str, Field(min_length=1)]


def _iso_date_only(value: object) -> object:
    """Accept a date or an ISO 8601 calendar date string (YYYY-MM-DD) and nothing else.

    Pydantic's lax mode would also take Unix timestamps and other shapes; the course's
    rule is ISO dates, so anything else fails here as a format violation.
    """
    # ValueError, not TypeError: Pydantic turns only ValueError into a validation error.
    if isinstance(value, datetime):
        raise ValueError("expected a calendar date (YYYY-MM-DD), not a timestamp")  # noqa: TRY004
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
        raise ValueError(f"date must be ISO format YYYY-MM-DD, got '{value}'")
    raise ValueError(f"date must be ISO format YYYY-MM-DD, got {type(value).__name__}")


IsoDate = Annotated[date, BeforeValidator(_iso_date_only)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Contact(Strict):
    """Contact info: the party's representative."""

    name: NonEmpty
    organization: NonEmpty
    email: EmailStr
    phone: str = Field(min_length=10)
    location: NonEmpty
    website: str | None = None


# ---------------------------------------------------------------- terms sheet


class Owner(Strict):
    """Company block of the job description: the owner issuing the RFP."""

    name: NonEmpty
    sector: NonEmpty                       # e.g. transportation, water, healthcare facilities
    size: OrgSize
    location: NonEmpty


class Requirements(Strict):
    """What the owner requires of the agreement."""

    required_clauses: list[NonEmpty] = Field(min_length=3)   # in priority order; first 3 are core
    preferred_clauses: list[NonEmpty] = Field(default_factory=list)
    professional_liability_min_usd: int = Field(gt=0)
    general_liability_min_usd: int = Field(gt=0)
    performance_period_months: int = Field(ge=1, le=60)
    risk_level: RiskLevel
    licensure_required: list[NonEmpty] = Field(default_factory=list)  # e.g. "PE (civil), Florida"


class TermsSheetMetadata(Strict):
    trace_id: str = Field(default_factory=_new_trace_id)
    generated_at: datetime = Field(default_factory=_now)
    prompt_template: NonEmpty = "terms_sheet_v1"
    is_niche_project: bool


class TermsSheet(Strict):
    owner: Owner
    project_title: NonEmpty
    project_type: NonEmpty                 # e.g. bridge rehabilitation, stormwater master plan
    discipline: NonEmpty                   # lead engineering discipline
    description: NonEmpty
    requirements: Requirements
    metadata: TermsSheetMetadata


# ---------------------------------------------------------------- agreement


class Licensure(Strict):
    """Education block of the resume: the consultant's professional registration."""

    credential: NonEmpty                   # e.g. "Professional Engineer (civil)"
    jurisdiction: NonEmpty
    issued_date: IsoDate
    expires_date: IsoDate | None = None

    @model_validator(mode="after")
    def _expiry_after_issue(self) -> Licensure:
        if self.expires_date is not None and self.expires_date <= self.issued_date:
            raise ValueError("expires_date must be after issued_date")
        return self


class FeeTerms(Strict):
    fee_type: FeeType
    fee_amount_usd: int = Field(gt=0)
    retainage_percent: float = Field(ge=0.0, le=10.0)
    payment_due_days: int = Field(ge=0, le=120)


class Milestone(Strict):
    name: NonEmpty
    due_date: IsoDate


class Schedule(Strict):
    """Experience block of the resume: the dated performance of the work."""

    commencement_date: IsoDate
    completion_date: IsoDate | None = None    # open-ended task-order agreements may omit it
    milestones: list[Milestone] = Field(default_factory=list)

    @model_validator(mode="after")
    def _dates_in_order(self) -> Schedule:
        if self.completion_date is not None:
            if self.completion_date <= self.commencement_date:
                raise ValueError("completion_date must be after commencement_date")
            for m in self.milestones:
                if not (self.commencement_date <= m.due_date <= self.completion_date):
                    raise ValueError(
                        f"milestone '{m.name}' falls outside the performance period"
                    )
        return self


class Clause(Strict):
    """Skills block of the resume: one clause, with how hard it binds the consultant."""

    heading: NonEmpty                      # as written, before normalization
    text: str = Field(min_length=20, max_length=1200)
    obligation: ObligationStrength
    references: list[NonEmpty] = Field(default_factory=list)  # standards or codes cited


class Insurance(Strict):
    professional_liability_usd: int = Field(ge=0)
    general_liability_usd: int = Field(ge=0)


class AgreementMetadata(Strict):
    trace_id: str = Field(default_factory=_new_trace_id)
    generated_at: datetime = Field(default_factory=_now)
    prompt_template: NonEmpty
    terms_sheet_trace_id: NonEmpty
    # set for generated records; absent for an agreement sent to the review API
    fit_level: FitLevel | None = None
    drafting_style: DraftingStyle | None = None


class Agreement(Strict):
    title: NonEmpty
    client: Contact
    consultant: Contact
    licensure: list[Licensure] = Field(min_length=1)
    schedule: Schedule
    fees: FeeTerms
    insurance: Insurance
    liability_cap_usd: int | None = Field(default=None, ge=0)   # None means uncapped
    risk_level: RiskLevel
    summary: NonEmpty                      # the recital or cover letter: read for awkward language
    # may be empty: an agreement without clauses is reviewable (and fails every overlap
    # check), as the course treats an empty skills list as an edge case, not an error
    clauses: list[Clause] = Field(default_factory=list)
    metadata: AgreementMetadata

    @field_validator("clauses")
    @classmethod
    def _no_duplicate_headings(cls, clauses: list[Clause]) -> list[Clause]:
        seen: set[str] = set()
        for c in clauses:
            key = c.heading.lower()
            if key in seen:
                raise ValueError(f"duplicate clause heading '{c.heading}'")
            seen.add(key)
        return clauses


class ReviewPair(Strict):
    pair_id: str = Field(default_factory=_new_trace_id)
    terms_sheet_trace_id: NonEmpty
    agreement_trace_id: NonEmpty
    fit_level: FitLevel
    drafting_style: DraftingStyle
    is_niche_project: bool
    created_at: datetime = Field(default_factory=_now)
