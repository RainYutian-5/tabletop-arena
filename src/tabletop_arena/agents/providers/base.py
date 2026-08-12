"""Provider plumbing: config, retry/timeout policy, call meta."""

from __future__ import annotations

import time
from typing import Any, Callable, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ProviderConfig(BaseModel):
    """Per-seat provider configuration."""

    kind: str  # "openai" | "anthropic" | "echo" | ...
    model_id: str
    api_key_env: str | None = None
    base_url: str | None = None
    temperature: float = 0.7
    max_retries: int = 2
    timeout_seconds: float = 30.0


def retry(fn: Callable[[], T], *, max_retries: int = 2) -> tuple[T, int]:
    """Run fn with simple retries. Returns (result, attempts_used)."""
    attempts = 0
    while True:
        try:
            return fn(), attempts
        except Exception:
            attempts += 1
            if attempts > max_retries:
                raise
            time.sleep(min(2**attempts, 8) * 0.1)


def timed(fn: Callable[[], T]) -> tuple[T, float]:
    start = time.perf_counter()
    result = fn()
    return result, (time.perf_counter() - start) * 1000.0


def call_meta(model_id: str, latency_ms: float, attempts: int, tokens: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "model_id": model_id,
        "latency_ms": round(latency_ms, 1),
        "attempts": attempts,
        "tokens": tokens or {},
    }
