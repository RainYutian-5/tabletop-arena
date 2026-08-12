"""Echo provider: deterministic no-network provider for tests and fuzzing.
Returns the first legal action schema's id with empty params."""

from __future__ import annotations

import json
from typing import Any


class EchoProvider:
    model_id = "echo/dev-null"

    def complete(self, prompt: str, *, json_schema: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
        return json.dumps({"effects": [], "rationale": "echo"}), {
            "tokens": {"prompt": len(prompt) // 4, "completion": 8},
            "latency_ms": 0.0,
        }
