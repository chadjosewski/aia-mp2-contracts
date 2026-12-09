"""Evaluation step 5: time the API over real HTTP and check its edge cases.

Start the service first, for example:
    $env:MP2_RUN_DIR="runs/run-002"; uv run uvicorn mp2.api:app --port 8092
then: uv run python tools/api_timing.py runs/run-002 http://127.0.0.1:8092 [--judge N]

Sends 30 representative pairs from the run's validated data without the judge, then the
edge cases, then (with --judge N) N pairs with the judge on. Writes api_timing.json in
the run directory.
"""

from __future__ import annotations

import argparse
import copy
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any

import httpx

from mp2.label_stage import latest
from mp2.runs import read_json, write_json


def _doc(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k != "metadata"}


def _timed(client: httpx.Client, method: str, url: str, **kw: Any) -> tuple[float, httpx.Response]:
    t0 = time.perf_counter()
    r = client.request(method, url, **kw)
    return round(time.perf_counter() - t0, 3), r


def _summary(times: list[float]) -> dict[str, float]:
    s = sorted(times)
    return {"n": len(s), "p50_s": statistics.median(s), "p95_s": s[int(0.95 * (len(s) - 1))],
            "max_s": s[-1]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("base_url")
    ap.add_argument("--judge", type=int, default=0)
    args = ap.parse_args()
    run = Path(args.run_dir)
    data = read_json(latest(run, "validated_data"))
    sheets = {r["metadata"]["trace_id"]: r for r in data["terms_sheet"]}
    pairs = [(sheets[a["metadata"]["terms_sheet_trace_id"]], a) for a in data["agreement"]]
    rng = random.Random("api-timing")
    sample = rng.sample(pairs, 30)
    url = args.base_url.rstrip("/")
    out: dict[str, Any] = {"run": run.name}
    with httpx.Client(timeout=120) as client:
        times = []
        for ts, ag in sample:
            t, r = _timed(client, "POST", f"{url}/review-contract",
                          json={"terms_sheet": _doc(ts), "agreement": _doc(ag)})
            assert r.status_code == 200, r.text[:300]
            times.append(t)
        out["review_without_judge"] = _summary(times) | {"target_s": 2.0}

        ts, ag = sample[0]
        edge: list[dict[str, Any]] = []
        empty = copy.deepcopy(_doc(ag))
        empty["clauses"] = []
        missing = copy.deepcopy(_doc(ag))
        del missing["schedule"]
        cases = [
            ("full pair", {"json": {"terms_sheet": _doc(ts), "agreement": _doc(ag)}}, 200),
            ("empty clause list", {"json": {"terms_sheet": _doc(ts), "agreement": empty}}, 200),
            ("missing field", {"json": {"terms_sheet": _doc(ts), "agreement": missing}}, 422),
            ("malformed JSON", {"content": b"{not json",
                                "headers": {"content-type": "application/json"}}, 422),
            ("wrong body shape", {"json": {"contract": "text"}}, 422),
        ]
        for name, kw, expected in cases:
            t, r = _timed(client, "POST", f"{url}/review-contract", **kw)
            edge.append({"case": name, "status": r.status_code, "expected": expected,
                         "seconds": t, "json": r.headers.get("content-type", "").startswith(
                             "application/json"), "handled": r.status_code == expected})
        for path in ("/health", "/analysis/failure-rates"):
            t, r = _timed(client, "GET", f"{url}{path}")
            edge.append({"case": f"GET {path}", "status": r.status_code, "expected": 200,
                         "seconds": t, "json": True, "handled": r.status_code == 200})
        out["edge_cases"] = edge

        if args.judge:
            jt, verdicts = [], 0
            for ts, ag in sample[: args.judge]:
                t, r = _timed(client, "POST", f"{url}/review-contract",
                              json={"terms_sheet": _doc(ts), "agreement": _doc(ag),
                                    "use_judge": True})
                jt.append(t)
                verdicts += r.json().get("judge") is not None
            out["review_with_judge"] = _summary(jt) | {"target_s": 10.0,
                                                       "verdicts_returned": verdicts}
    write_json(run / "api_timing.json", out)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
