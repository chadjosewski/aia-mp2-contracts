"""Service hardening: settings checked at start-up, request ids, request logs without bodies."""

from __future__ import annotations

import copy
import json
import logging

import pytest
from fastapi.testclient import TestClient

from mp2 import api, logs
from mp2.settings import ServiceSettings, SettingsError, load_settings


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(logs.JsonFormatter())
        self.lines: list[dict] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(json.loads(self.format(record)))


@pytest.fixture
def captured():
    handler = _Capture()
    logger = logging.getLogger(logs.LOGGER_NAME)
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)


@pytest.fixture
def client(monkeypatch):
    for name in ("MP2_RUN_DIR", "MP2_CONFIG", "MP2_JUDGE_PROMPT", "MP2_LOG_LEVEL",
                 "MP2_LOG_FORMAT", "MP2_THRESHOLDS"):
        monkeypatch.delenv(name, raising=False)
    api.app.state.judge_loaded = False
    return TestClient(api.app)


def _body(ts, ag):
    ts, ag = copy.deepcopy(ts), copy.deepcopy(ag)
    ts.pop("metadata")
    ag.pop("metadata")
    return {"terms_sheet": ts, "agreement": ag}


# --- settings -------------------------------------------------------------------------------

def test_defaults_work_from_a_checkout() -> None:
    settings = load_settings({})
    assert settings == ServiceSettings()
    assert settings.log_format == "json" and not settings.judge_configured


@pytest.mark.parametrize("name", ["MP2_THRESHOLDS", "MP2_CONFIG", "MP2_JUDGE_PROMPT"])
def test_a_missing_file_names_its_variable(tmp_path, name) -> None:
    with pytest.raises(SettingsError, match=name):
        load_settings({name: str(tmp_path / "nope.toml")})


def test_a_missing_run_folder_names_its_variable(tmp_path) -> None:
    with pytest.raises(SettingsError, match="MP2_RUN_DIR"):
        load_settings({"MP2_RUN_DIR": str(tmp_path / "no-run")})


def test_log_settings_are_checked() -> None:
    assert load_settings({"MP2_LOG_LEVEL": "debug", "MP2_LOG_FORMAT": "TEXT"}).log_level == "DEBUG"
    with pytest.raises(SettingsError, match="MP2_LOG_LEVEL"):
        load_settings({"MP2_LOG_LEVEL": "loud"})
    with pytest.raises(SettingsError, match="MP2_LOG_FORMAT"):
        load_settings({"MP2_LOG_FORMAT": "xml"})


def test_a_bad_setting_stops_start_up(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("MP2_CONFIG", str(tmp_path / "missing.toml"))
    # The context manager runs the start-up hook.
    with pytest.raises(SettingsError, match="MP2_CONFIG"), TestClient(api.app):
        pass


# --- request ids and logs -------------------------------------------------------------------

def test_every_response_carries_a_request_id(client) -> None:
    r = client.get("/health")
    assert r.status_code == 200 and len(r.headers["X-Request-ID"]) == 32
    assert r.json()["version"] == api.VERSION


def test_a_well_formed_caller_id_is_kept_and_a_bad_one_replaced(client) -> None:
    assert client.get("/health", headers={"X-Request-ID": "abc-123"}).headers[
        "X-Request-ID"] == "abc-123"
    replaced = client.get("/health", headers={"X-Request-ID": "x" * 65}).headers["X-Request-ID"]
    assert replaced != "x" * 65 and len(replaced) == 32


def test_one_log_line_per_request_and_no_body(client, captured, terms_sheet_raw,
                                              agreement_raw) -> None:
    r = client.post("/review-contract", json=_body(terms_sheet_raw, agreement_raw),
                    headers={"X-Request-ID": "req-1"})
    assert r.status_code == 200
    lines = [line for line in captured.lines if line.get("request_id") == "req-1"]
    assert len(lines) == 1
    line = lines[0]
    assert (line["method"], line["path"], line["status"]) == ("POST", "/review-contract", 200)
    assert line["duration_ms"] >= 0
    text = json.dumps(captured.lines)
    for secret in (terms_sheet_raw["project_title"], terms_sheet_raw["owner"]["name"]):
        assert secret not in text


def test_a_crash_is_a_json_500_with_the_request_id(client, captured, monkeypatch) -> None:
    def boom(*_a, **_k):
        raise RuntimeError("boom")

    monkeypatch.setattr(api, "load_settings", boom)
    r = client.get("/health", headers={"X-Request-ID": "req-crash"})
    assert r.status_code == 500
    assert r.json() == {"error": "internal_error", "request_id": "req-crash"}
    assert r.headers["X-Request-ID"] == "req-crash"
    [line] = [x for x in captured.lines if x.get("request_id") == "req-crash"]
    assert line["status"] == 500 and line["error"] == "RuntimeError" and "exception" in line


def test_a_setting_broken_after_start_up_is_a_configuration_error(client, tmp_path,
                                                                  monkeypatch) -> None:
    monkeypatch.setenv("MP2_RUN_DIR", str(tmp_path / "gone"))
    r = client.get("/analysis/failure-rates")
    assert r.status_code == 500
    assert r.json()["error"] == "configuration_error" and "MP2_RUN_DIR" in r.json()["detail"]
