"""Hand-written fixtures. Invented names and figures only; no real contract text."""

from __future__ import annotations

import copy
from typing import Any

import pytest

_TERMS_SHEET: dict[str, Any] = {
    "owner": {
        "name": "Harbor County Public Works",
        "sector": "transportation",
        "size": "public_agency",
        "location": "Harbor County, FL",
    },
    "project_title": "Mill Creek Bridge Rehabilitation",
    "project_type": "bridge rehabilitation",
    "discipline": "structural",
    "description": "Design and construction-phase services for a two-span bridge deck repair.",
    "requirements": {
        "required_clauses": [
            "Standard of Care",
            "Limitation of Liability",
            "Professional Liability Insurance",
            "Indemnification",
            "Termination for Convenience",
        ],
        "preferred_clauses": ["Dispute Resolution"],
        "professional_liability_min_usd": 2_000_000,
        "general_liability_min_usd": 1_000_000,
        "performance_period_months": 14,
        "risk_level": 1,
        "licensure_required": ["Professional Engineer (structural), Florida"],
    },
    "metadata": {"trace_id": "ts-0001", "is_niche_project": False},
}

_AGREEMENT: dict[str, Any] = {
    "title": "Professional Services Agreement: Mill Creek Bridge Rehabilitation",
    "client": {
        "name": "Dana Ruiz",
        "organization": "Harbor County Public Works",
        "email": "d.ruiz@harbor-county.example",
        "phone": "+1 555 010 2233",
        "location": "Harbor County, FL",
    },
    "consultant": {
        "name": "Sam Okafor",
        "organization": "Okafor Structural LLC",
        "email": "sam@okafor-structural.example",
        "phone": "+1 555 010 4455",
        "location": "Tampa, FL",
    },
    "licensure": [
        {
            "credential": "Professional Engineer (structural)",
            "jurisdiction": "Florida",
            "issued_date": "2014-03-01",
            "expires_date": "2027-02-28",
        }
    ],
    "schedule": {
        "commencement_date": "2027-01-04",
        "completion_date": "2028-02-25",
        "milestones": [{"name": "60% design", "due_date": "2027-05-14"}],
    },
    "fees": {
        "fee_type": "lump_sum",
        "fee_amount_usd": 480_000,
        "retainage_percent": 5.0,
        "payment_due_days": 30,
    },
    "insurance": {"professional_liability_usd": 2_000_000, "general_liability_usd": 1_000_000},
    "liability_cap_usd": 2_000_000,
    "risk_level": 1,
    "summary": "The consultant will provide design and construction-phase services for the "
    "rehabilitation of the Mill Creek bridge deck.",
    "clauses": [
        {
            "heading": "Article 4 - Standard of Care",
            "text": "Services are performed with the care and skill ordinarily used by members "
            "of the profession practicing under similar conditions.",
            "obligation": "standard",
        },
        {
            "heading": "Limitation of Liability",
            "text": "The consultant's total liability is limited to the amount of its "
            "professional liability insurance.",
            "obligation": "standard",
        },
    ],
    "metadata": {
        "trace_id": "ag-0001",
        "prompt_template": "agreement_v1",
        "terms_sheet_trace_id": "ts-0001",
        "fit_level": "partial",
        "drafting_style": "public_agency_form",
    },
}


@pytest.fixture
def terms_sheet_raw() -> dict[str, Any]:
    return copy.deepcopy(_TERMS_SHEET)


@pytest.fixture
def agreement_raw() -> dict[str, Any]:
    return copy.deepcopy(_AGREEMENT)
