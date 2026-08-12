"""Per-match metrics from the event stream."""

from __future__ import annotations

from typing import Any

from tabletop_arena.core.events import Event


def match_metrics(events: list[Event]) -> dict[str, Any]:
    tokens_prompt = tokens_completion = 0
    latencies: list[float] = []
    by_type: dict[str, int] = {}
    interventions = 0
    adjudications = 0
    for e in events:
        by_type[e.type] = by_type.get(e.type, 0) + 1
        tok = e.meta.get("tokens") or {}
        tokens_prompt += tok.get("prompt", 0)
        tokens_completion += tok.get("completion", 0)
        if "latency_ms" in e.meta:
            latencies.append(e.meta["latency_ms"])
        if e.type == "coach_directive_applied":
            interventions += 1
        if "adjudicator" in e.meta:
            adjudications += 1
    return {
        "events": len(events),
        "by_type": by_type,
        "tokens": {"prompt": tokens_prompt, "completion": tokens_completion},
        "latency_ms_avg": round(sum(latencies) / len(latencies), 1) if latencies else None,
        "human_interventions": interventions,
        "adjudications": adjudications,
    }
