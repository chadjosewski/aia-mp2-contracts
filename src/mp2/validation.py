"""Schema validation and error categorization.

Every Pydantic error is sorted into one of the course's four categories, so the
validation report and the correction prompt can say what kind of fix a record needs.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import BaseModel, ValidationError

from mp2.schemas import Agreement, TermsSheet


class ErrorCategory(str, Enum):
    MISSING_FIELD = "missing_required_field"
    TYPE_MISMATCH = "type_mismatch"
    FORMAT_VIOLATION = "format_violation"
    LOGICAL_INCONSISTENCY = "logical_inconsistency"


# Pydantic error types, grouped. Anything not listed falls back by the rules in categorize().
_MISSING = {"missing", "too_short"}          # too_short: a required list left empty
_FORMAT = {"value_error.email", "string_too_short", "string_too_long", "string_pattern_mismatch",
           "date_from_datetime_parsing", "date_parsing", "datetime_parsing",
           # out-of-range numbers (retainage, period, payment days) are format violations,
           # as the course counts GPA and years-of-experience bounds
           "greater_than", "greater_than_equal", "less_than", "less_than_equal",
           "extra_forbidden"}
# An unknown enum value (obligation strength, fee type) is a type mismatch, as the course
# counts an invalid proficiency level.
_LOGICAL_MARKERS = ("must be after", "outside the performance period", "duplicate clause heading")


@dataclass(frozen=True)
class FieldError:
    category: ErrorCategory
    field_path: str           # dotted, with list indexes replaced by []: "schedule.milestones[].due_date"
    error_type: str
    message: str
    invalid_value: Any


def _path(loc: tuple[Any, ...]) -> str:
    parts: list[str] = []
    for item in loc:
        if isinstance(item, int):
            if parts:
                parts[-1] += "[]"
        else:
            parts.append(str(item))
    return ".".join(parts)


def categorize(err: dict[str, Any]) -> ErrorCategory:
    etype: str = err.get("type", "")
    msg: str = err.get("msg", "")
    if etype in _MISSING:
        return ErrorCategory.MISSING_FIELD
    if etype == "value_error":
        if any(m in msg for m in _LOGICAL_MARKERS):
            return ErrorCategory.LOGICAL_INCONSISTENCY
        if "email" in msg.lower() or "iso format" in msg.lower() or "timestamp" in msg:
            return ErrorCategory.FORMAT_VIOLATION
        return ErrorCategory.LOGICAL_INCONSISTENCY
    if etype in _FORMAT:
        return ErrorCategory.FORMAT_VIOLATION
    # int_parsing, int_type, bool_parsing, list_type, model_type, string_type, float_parsing ...
    return ErrorCategory.TYPE_MISMATCH


def field_errors(exc: ValidationError) -> list[FieldError]:
    out: list[FieldError] = []
    for err in exc.errors(include_url=False):
        out.append(
            FieldError(
                category=categorize(err),
                field_path=_path(tuple(err.get("loc", ()))),
                error_type=err.get("type", ""),
                message=err.get("msg", ""),
                invalid_value=err.get("input"),
            )
        )
    return out


@dataclass
class ValidationOutcome:
    record_id: str
    kind: str                                  # "terms_sheet" | "agreement"
    valid: bool
    model: BaseModel | None = None
    errors: list[FieldError] = field(default_factory=list)
    raw: dict[str, Any] | None = None


def _record_id(raw: dict[str, Any]) -> str:
    meta = raw.get("metadata") if isinstance(raw, dict) else None
    if isinstance(meta, dict) and meta.get("trace_id"):
        return str(meta["trace_id"])
    return "unknown"


def validate_record(raw: dict[str, Any] | str, kind: str) -> ValidationOutcome:
    """Validate one generated record. `raw` is the parsed JSON object or its text."""
    schema: type[BaseModel] = {"terms_sheet": TermsSheet, "agreement": Agreement}[kind]
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as exc:
            fe = FieldError(ErrorCategory.TYPE_MISMATCH, "", "json_invalid", str(exc), raw[:200])
            return ValidationOutcome("unknown", kind, False, errors=[fe], raw=None)
    try:
        model = schema.model_validate(raw)
    except ValidationError as exc:
        return ValidationOutcome(_record_id(raw), kind, False, errors=field_errors(exc), raw=raw)
    return ValidationOutcome(_record_id(raw), kind, True, model=model, raw=raw)


def failure_modes(outcomes: list[ValidationOutcome]) -> dict[str, Any]:
    """Counts behind schema_failure_modes_{timestamp}.json and the validation heatmap."""
    total = len(outcomes)
    invalid = [o for o in outcomes if not o.valid]
    by_category: Counter[str] = Counter()
    by_field_category: Counter[tuple[str, str]] = Counter()
    for o in invalid:
        for e in o.errors:
            by_category[e.category.value] += 1
            by_field_category[(e.field_path, e.category.value)] += 1
    return {
        "records": total,
        "valid": total - len(invalid),
        "invalid": len(invalid),
        "validation_rate": (total - len(invalid)) / total if total else 0.0,
        "errors_by_category": dict(by_category),
        "errors_by_field_and_category": [
            {"field": f, "category": c, "count": n}
            for (f, c), n in by_field_category.most_common()
        ],
    }
