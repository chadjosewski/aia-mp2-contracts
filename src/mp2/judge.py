"""The optional LLM judge: subtle issues the rules miss.

It reads one terms sheet and one agreement and returns the course's judge schema, adapted:
implausible commitments for hallucinations and vague language for awkward language. It is
off unless a request asks for it, and it is never presented as calibrated: its agreement
with the human labels is measured separately and reported as hit rates on human passes
and on human fails.
"""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

from pydantic import BaseModel, Field

from mp2.llm import CallResult, LLMSettings, StructuredLLM
from mp2.schemas import Agreement, TermsSheet


class JudgeVerdict(BaseModel):
    has_implausible_commitments: bool
    implausible_commitment_details: str
    has_vague_language: bool
    vague_language_details: str
    overall_quality_score: float = Field(ge=0.0, le=1.0)
    fit_assessment: str
    recommendations: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)


def _document(model: BaseModel) -> str:
    body = model.model_dump(mode="json", exclude={"metadata"})
    return json.dumps(body, indent=2, ensure_ascii=False)


class Judge:
    def __init__(self, settings: LLMSettings, prompt: Path = Path("prompts/judge_v1.md")):
        self.llm = StructuredLLM(settings)
        self.template = prompt.read_text(encoding="utf-8")
        self.prompt_name = prompt.stem

    def review(self, sheet: TermsSheet, agreement: Agreement) -> CallResult:
        text = Template(self.template).substitute(
            terms_sheet=_document(sheet), agreement=_document(agreement))
        return self.llm.call(JudgeVerdict, [{"role": "user", "content": text}])
