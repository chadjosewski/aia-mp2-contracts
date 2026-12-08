"""The API's endpoints and the brief's edge cases."""

from __future__ import annotations

import copy

import pytest
from fastapi.testclient import TestClient

from mp2 import api
from mp2.runs import write_json


@pytest.fixture
def client(tmp_path, monkeypatch):
    run = tmp_path / "run-x"
    run.mkdir()
    write_json(run / "failure_stats_20261208T000000Z.json",
               {"run_id": "run-x", "pairs": 3, "rates_overall": {"low_overlap": 0.33}})
    monkeypatch.setenv("MP2_RUN_DIR", str(run))
    monkeypatch.delenv("MP2_CONFIG", raising=False)
    api.app.state.judge_loaded = False
    return TestClient(api.app)


def _body(ts, ag, **extra):
    ts, ag = copy.deepcopy(ts), copy.deepcopy(ag)
    ts.pop("metadata")
    ag.pop("metadata")
    return {"terms_sheet": ts, "agreement": ag, **extra}


def test_health(client) -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_failure_rates(client) -> None:
    r = client.get("/analysis/failure-rates")
    assert r.status_code == 200 and r.json()["pairs"] == 3


def test_review(client, terms_sheet_raw, agreement_raw) -> None:
    r = client.post("/review-contract", json=_body(terms_sheet_raw, agreement_raw))
    assert r.status_code == 200
    data = r.json()
    assert data["flags"]["missing_core_clauses"] is True
    assert data["failure_count"] == len(data["recommendations"])
    assert data["judge"] is None and data["timing_ms"]["rules"] < 2000


def test_empty_clause_list(client, terms_sheet_raw, agreement_raw) -> None:
    agreement_raw["clauses"] = []
    r = client.post("/review-contract", json=_body(terms_sheet_raw, agreement_raw))
    assert r.status_code == 200
    assert r.json()["clause_overlap"] == 0.0 and r.json()["flags"]["low_overlap"]


def test_missing_field_is_422_with_category(client, terms_sheet_raw, agreement_raw) -> None:
    del agreement_raw["schedule"]
    r = client.post("/review-contract", json=_body(terms_sheet_raw, agreement_raw))
    assert r.status_code == 422
    errs = r.json()["detail"]["agreement"]
    assert errs[0]["field"] == "schedule" and errs[0]["category"] == "missing_required_field"


def test_malformed_json_is_422(client) -> None:
    r = client.post("/review-contract", content=b"{not json",
                    headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["error"] == "invalid_request"


def test_judge_requested_but_not_configured(client, terms_sheet_raw, agreement_raw) -> None:
    r = client.post("/review-contract",
                    json=_body(terms_sheet_raw, agreement_raw, use_judge=True))
    assert r.status_code == 200
    assert r.json()["judge"] is None and "not configured" in r.json()["judge_error"]
