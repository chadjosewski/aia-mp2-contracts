"""Langfuse tracing: off without keys, one trace per review, no contract text by default.

Spans are captured in memory with an OpenTelemetry exporter; nothing is sent anywhere.
"""

from __future__ import annotations

import copy
import itertools
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langfuse import LangfuseOtelSpanAttributes as A
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from mp2 import api, tracing
from mp2.judge import JudgeVerdict
from mp2.llm import Attempt, CallResult, LLMSettings

_keys = itertools.count()


def _body(ts, ag, **extra):
    ts, ag = copy.deepcopy(ts), copy.deepcopy(ag)
    ts.pop("metadata")
    ag.pop("metadata")
    return {"terms_sheet": ts, "agreement": ag, **extra}


class _FakeJudge:
    """Stands in for mp2.judge.Judge: a fixed verdict and token counts, no model call."""

    def __init__(self, parsed=True):
        self.llm = SimpleNamespace(settings=LLMSettings(
            base_url="http://127.0.0.1:9/v1", model="judge-model", temperature=0.0,
            max_tokens=1500))
        self.prompt_name = "judge_v2"
        self.parsed = parsed

    def review(self, sheet, agreement):
        verdict = JudgeVerdict(
            has_implausible_commitments=True,
            implausible_commitment_details="Guarantees a fixed completion date.",
            has_vague_language=False, vague_language_details="",
            overall_quality_score=0.4, fit_assessment="Partial fit.",
            recommendations=["Remove the guarantee."], red_flags=[])
        return CallResult(
            parsed=verdict if self.parsed else None,
            attempts=[Attempt(attempt=1, prompt_tokens=900, completion_tokens=120)],
            reported_model="judge-model",
            error=None if self.parsed else "no valid verdict")


@pytest.fixture
def no_tracing(monkeypatch):
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "MP2_TRACING",
                 "MP2_TRACE_CONTENT", "MP2_RUN_DIR", "MP2_CONFIG"):
        monkeypatch.delenv(name, raising=False)
    tracing.reset()
    yield
    tracing.reset()


@pytest.fixture
def traced(monkeypatch, no_tracing):
    """Tracing on, with spans kept in memory. Each test gets its own key pair, because
    the Langfuse SDK keeps one client per public key."""
    n = next(_keys)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", f"pk-lf-test-{n}")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", f"sk-lf-test-{n}")
    exporter = InMemorySpanExporter()
    tracing.configure(release="test", span_exporter=exporter,
                      base_url="http://127.0.0.1:9")
    api.app.state.judge_loaded = True
    api.app.state.judge = _FakeJudge()
    yield exporter
    api.app.state.judge_loaded = False
    api.app.state.judge = None


def _spans(exporter):
    tracing.flush()
    return {s.name: s for s in exporter.get_finished_spans()}


def test_off_without_keys(no_tracing, terms_sheet_raw, agreement_raw) -> None:
    assert not tracing.enabled_by_env({})
    assert not tracing.enabled_by_env({"LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk",
                                       "MP2_TRACING": "off"})
    r = TestClient(api.app).post("/review-contract", json=_body(terms_sheet_raw, agreement_raw))
    assert r.status_code == 200 and "X-Trace-ID" not in r.headers
    assert tracing.client() is None


def test_one_trace_per_review_with_rules_and_judge(traced, terms_sheet_raw,
                                                   agreement_raw) -> None:
    r = TestClient(api.app).post(
        "/review-contract", json=_body(terms_sheet_raw, agreement_raw, use_judge=True),
        headers={"X-Request-ID": "req-trace"})
    assert r.status_code == 200 and r.json()["judge"]["has_implausible_commitments"]
    spans = _spans(traced)
    assert {"review-contract", "rules", "judge"} <= spans.keys()
    top, rules, judge = spans["review-contract"], spans["rules"], spans["judge"]
    # one trace: the children sit under the top span, and the response names it
    assert rules.context.trace_id == judge.context.trace_id == top.context.trace_id
    assert rules.parent.span_id == top.context.span_id
    assert r.headers["X-Trace-ID"] == format(top.context.trace_id, "032x")
    assert top.attributes[A.TRACE_NAME] == "review-contract"
    assert top.attributes[f"{A.TRACE_METADATA}.request_id"] == "req-trace"
    # the judge is a generation with its model, settings and token counts
    assert judge.attributes[A.OBSERVATION_TYPE] == "generation"
    assert judge.attributes[A.OBSERVATION_MODEL] == "judge-model"
    usage = json.loads(judge.attributes[A.OBSERVATION_USAGE_DETAILS])
    assert usage == {"input": 900, "output": 120}


def test_no_contract_text_by_default(traced, terms_sheet_raw, agreement_raw) -> None:
    TestClient(api.app).post(
        "/review-contract", json=_body(terms_sheet_raw, agreement_raw, use_judge=True))
    spans = _spans(traced)
    exported = json.dumps({name: dict(s.attributes) for name, s in spans.items()})
    for text in (terms_sheet_raw["project_title"], terms_sheet_raw["owner"]["name"],
                 agreement_raw["title"], "Guarantees a fixed completion date."):
        assert text not in exported
    assert A.OBSERVATION_INPUT not in spans["review-contract"].attributes
    verdict = json.loads(spans["judge"].attributes[A.OBSERVATION_OUTPUT])
    assert set(verdict) == {"has_implausible_commitments", "has_vague_language",
                            "overall_quality_score"}


def test_content_is_sent_only_when_asked(traced, monkeypatch, terms_sheet_raw,
                                         agreement_raw) -> None:
    monkeypatch.setenv("MP2_TRACE_CONTENT", "1")
    TestClient(api.app).post(
        "/review-contract", json=_body(terms_sheet_raw, agreement_raw, use_judge=True))
    spans = _spans(traced)
    assert terms_sheet_raw["project_title"] in spans["review-contract"].attributes[
        A.OBSERVATION_INPUT]
    assert "Guarantees a fixed completion date." in spans["judge"].attributes[
        A.OBSERVATION_OUTPUT]


def test_a_failed_judge_is_an_error_generation(traced, terms_sheet_raw, agreement_raw) -> None:
    api.app.state.judge = _FakeJudge(parsed=False)
    r = TestClient(api.app).post(
        "/review-contract", json=_body(terms_sheet_raw, agreement_raw, use_judge=True))
    assert r.json()["judge_error"] == "no valid verdict"
    judge = _spans(traced)["judge"]
    assert judge.attributes[A.OBSERVATION_LEVEL] == "ERROR"


def test_an_invalid_body_is_a_warning_trace(traced, terms_sheet_raw, agreement_raw) -> None:
    del agreement_raw["schedule"]
    r = TestClient(api.app).post("/review-contract", json=_body(terms_sheet_raw, agreement_raw))
    assert r.status_code == 422
    spans = _spans(traced)
    assert "rules" not in spans
    assert spans["review-contract"].attributes[A.OBSERVATION_LEVEL] == "WARNING"
