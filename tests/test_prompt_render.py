"""Every agreement prompt version renders with no placeholder left over."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from mp2.generate import agreement_prompt, load_styles
from mp2.plan import plan_agreements, plan_terms_sheets

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("version", ["agreement_v1", "agreement_v2"])
def test_agreement_prompt_renders(version: str, terms_sheet_raw) -> None:
    sheets = plan_terms_sheets(2, 20261208)
    plans = plan_agreements(sheets, (5, 5), 20261208)
    template = (ROOT / f"prompts/{version}.md").read_text(encoding="utf-8")
    styles = load_styles(ROOT / "prompts/styles_v1.toml")
    text = agreement_prompt(template, terms_sheet_raw, sheets[0], plans[0], styles,
                            date(2027, 2, 1), "2026-12-08")
    assert "$" not in text
    if version == "agreement_v2":
        assert "Today is 2026-12-08" in text
