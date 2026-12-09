"""Time one small JSON call to an OpenAI-compatible endpoint.

Usage: uv run python tools/ping_model.py <base_url> <model>
"""

from __future__ import annotations

import sys
import time

import httpx


def main(base_url: str, model: str) -> None:
    body = {
        "model": model, "temperature": 0, "max_tokens": 300,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": 'Return JSON {"ok": true, "note": "<one '
                      'sentence on what a limitation of liability clause does>"}'}],
    }
    t0 = time.perf_counter()
    r = httpx.post(f"{base_url.rstrip('/')}/chat/completions", json=body, timeout=180)
    r.raise_for_status()
    data = r.json()
    print(f"{time.perf_counter() - t0:.1f}s", data["choices"][0]["message"]["content"],
          data.get("timings", {}).get("predicted_per_second"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
