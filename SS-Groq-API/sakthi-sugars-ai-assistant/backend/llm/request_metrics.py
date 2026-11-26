import time
import uuid
from contextvars import ContextVar
from contextlib import contextmanager
from typing import Any, Iterator


_CURRENT_REQUEST: ContextVar[dict[str, Any] | None] = ContextVar(
    "llm_request_metrics", default=None
)


@contextmanager
def llm_request_metrics() -> Iterator[dict[str, Any]]:
    current = _CURRENT_REQUEST.get()
    if current is not None:
        yield current
        return

    metrics: dict[str, Any] = {
        "request_id": str(uuid.uuid4()),
        "llm_call_count": 0,
        "llm_latency_ms": 0.0,
        "started_at": time.perf_counter(),
    }
    token = _CURRENT_REQUEST.set(metrics)
    try:
        yield metrics
    finally:
        _CURRENT_REQUEST.reset(token)


@contextmanager
def measure_llm_call() -> Iterator[None]:
    metrics = _CURRENT_REQUEST.get()
    started = time.perf_counter()
    if metrics is not None:
        metrics["llm_call_count"] += 1
    try:
        yield
    finally:
        if metrics is not None:
            metrics["llm_latency_ms"] += (time.perf_counter() - started) * 1000


def current_request_metrics() -> dict[str, Any] | None:
    return _CURRENT_REQUEST.get()
