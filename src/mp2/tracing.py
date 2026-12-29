"""Optional Langfuse tracing for the review API.

Tracing is on only when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (and
MP2_TRACING is not "off"); otherwise every call here is a no-op and the langfuse package
is not imported. The Langfuse SDK reads LANGFUSE_BASE_URL and its other settings itself.

One review is one trace: a "review-contract" span with a "rules" span and, when the judge
runs, a "judge" generation under it, carrying the model, its sampling settings, token
counts and latency. By default no contract text leaves the service: inputs are not sent,
and outputs are the flags and scores only. MP2_TRACE_CONTENT=1 also sends the terms sheet,
the agreement and the judge's full verdict, for a self-hosted Langfuse.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

_client: Any = None
_configured = False


class _Null:
    """Stands in for an observation when tracing is off."""

    def update(self, **_: Any) -> _Null:
        return self


def enabled_by_env(env: dict[str, str] | None = None) -> bool:
    env = dict(os.environ) if env is None else env
    if env.get("MP2_TRACING", "").strip().lower() in ("off", "0", "false", "no"):
        return False
    return bool(env.get("LANGFUSE_PUBLIC_KEY") and env.get("LANGFUSE_SECRET_KEY"))


def content_by_env(env: dict[str, str] | None = None) -> bool:
    env = dict(os.environ) if env is None else env
    return env.get("MP2_TRACE_CONTENT", "").strip().lower() in ("1", "true", "yes", "on")


def configure(release: str | None = None, **client_kwargs: Any) -> Any:
    """Create the Langfuse client if tracing is on. Tests pass a span_exporter here."""
    global _client, _configured
    _configured = True
    if not enabled_by_env():
        _client = None
        return None
    from langfuse import Langfuse

    _client = Langfuse(release=release, **client_kwargs)
    return _client


def client() -> Any:
    if not _configured:
        configure()
    return _client


def reset() -> None:
    """Forget the client, so the next call reads the environment again (for tests)."""
    global _client, _configured
    _client, _configured = None, False


def flush() -> None:
    if _client is not None:
        _client.flush()


def shutdown() -> None:
    if _client is not None:
        _client.shutdown()


@contextmanager
def span(name: str, **fields: Any) -> Iterator[Any]:
    lf = client()
    if lf is None:
        yield _Null()
        return
    with lf.start_as_current_observation(name=name, as_type="span", **fields) as obs:
        yield obs


@contextmanager
def generation(name: str, **fields: Any) -> Iterator[Any]:
    lf = client()
    if lf is None:
        yield _Null()
        return
    with lf.start_as_current_observation(name=name, as_type="generation", **fields) as obs:
        yield obs


@contextmanager
def trace(name: str, *, request_id: str, tags: list[str], metadata: dict[str, Any]
          ) -> Iterator[tuple[Any, str | None]]:
    """Open the trace's top span. Yields the span and the Langfuse trace id (None when off)."""
    lf = client()
    if lf is None:
        yield _Null(), None
        return
    from langfuse import propagate_attributes

    with propagate_attributes(trace_name=name, tags=tags,
                              metadata={"request_id": request_id}), \
            lf.start_as_current_observation(name=name, as_type="span",
                                            metadata=metadata) as obs:
        yield obs, lf.get_current_trace_id()
