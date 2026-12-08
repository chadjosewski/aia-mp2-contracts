"""Run configuration, read from a TOML file."""

from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from mp2.llm import LLMSettings


class RunSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    terms_sheets: int = Field(default=50, ge=1)
    agreements_per_sheet: tuple[int, int] = (5, 10)
    seed: int = 20261208
    terms_sheet_prompt: Path = Path("prompts/terms_sheet_v1.md")
    agreement_prompt: Path = Path("prompts/agreement_v1.md")
    styles_path: Path = Path("prompts/styles_v1.toml")
    runs_dir: Path = Path("runs")


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generator: LLMSettings
    corrector: LLMSettings | None = None
    judge: LLMSettings | None = None
    run: RunSettings = Field(default_factory=RunSettings)


def load_config(path: Path) -> Config:
    return Config(**tomllib.loads(path.read_text(encoding="utf-8")))
