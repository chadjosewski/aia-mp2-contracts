"""The review service's settings, read from environment variables once at start-up.

Every setting has a default that works from a checkout, so `uv run uvicorn mp2.api:app` still
runs with nothing set. A setting that names a missing file stops the service at start-up with
a message that says which variable is wrong, instead of failing on the first request.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
LOG_FORMATS = ("json", "text")


class SettingsError(ValueError):
    """A setting is invalid. The message names the environment variable."""


@dataclass(frozen=True)
class ServiceSettings:
    thresholds: Path = Path("config/labels_v3.toml")
    run_dir: Path | None = None
    config: Path | None = None
    judge_prompt: Path | None = None
    log_level: str = "INFO"
    log_format: str = "json"

    @property
    def judge_configured(self) -> bool:
        return self.config is not None


def _path(env: Mapping[str, str], name: str) -> Path | None:
    value = env.get(name, "").strip()
    return Path(value) if value else None


def _choice(env: Mapping[str, str], name: str, choices: tuple[str, ...], default: str,
            *, upper: bool) -> str:
    value = env.get(name, "").strip() or default
    value = value.upper() if upper else value.lower()
    if value not in choices:
        raise SettingsError(f"{name}={value!r} is not one of: {', '.join(choices)}")
    return value


def load_settings(env: Mapping[str, str] | None = None) -> ServiceSettings:
    """Read and check the settings. `env` defaults to the process environment."""
    env = os.environ if env is None else env
    settings = ServiceSettings(
        thresholds=_path(env, "MP2_THRESHOLDS") or ServiceSettings.thresholds,
        run_dir=_path(env, "MP2_RUN_DIR"),
        config=_path(env, "MP2_CONFIG"),
        judge_prompt=_path(env, "MP2_JUDGE_PROMPT"),
        log_level=_choice(env, "MP2_LOG_LEVEL", LOG_LEVELS, "INFO", upper=True),
        log_format=_choice(env, "MP2_LOG_FORMAT", LOG_FORMATS, "json", upper=False),
    )
    checks = (("MP2_THRESHOLDS", settings.thresholds, "file"),
              ("MP2_CONFIG", settings.config, "file"),
              ("MP2_JUDGE_PROMPT", settings.judge_prompt, "file"),
              ("MP2_RUN_DIR", settings.run_dir, "folder"))
    for name, path, kind in checks:
        if path is None:
            continue
        exists = path.is_file() if kind == "file" else path.is_dir()
        if not exists:
            raise SettingsError(f"{name}: no {kind} at {path}")
    return settings
