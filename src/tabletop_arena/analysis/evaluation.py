"""Cross-model evaluation over many matches.

Asymmetric games (a wolf seat is not a villager seat) require correction:
raw seat win rates are meaningless without knowing role assignment. This
module buckets results by (model, faction) and computes Wilson confidence
intervals; richer rating systems (TrueSkill/ELO variants) plug in later.
"""

from __future__ import annotations

import math
from typing import Any

from tabletop_arena.persistence.store import MatchStore


def wilson_interval(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def winrate_matrix(store: MatchStore, game_id: str) -> dict[str, Any]:
    """Aggregate wins per (model_id, faction) across all matches of a game.

    Model identity is read from seat_assigned / decision event meta.
    Returns rows: {model, faction, games, wins, winrate, ci95}.
    """
    buckets: dict[tuple[str, str], list[int]] = {}  # (model, faction) -> [wins, games]
    for match in store.list_matches(game_id):
        if match["winners"] is None:
            continue
        winners = set(match["winners"])
        seat_model: dict[int, str] = {}
        seat_faction: dict[int, str] = {}
        for event in store.iter_events(match["match_id"]):
            if event.type == "seat_assigned":
                seat_model[event.payload["seat_id"]] = event.meta.get("model_id", "unknown")
                seat_faction[event.payload["seat_id"]] = event.payload.get("faction", "?")
        for seat_id, model in seat_model.items():
            faction = seat_faction.get(seat_id, "?")
            key = (model, faction)
            bucket = buckets.setdefault(key, [0, 0])
            bucket[1] += 1
            if faction in winners or str(seat_id) in winners:
                bucket[0] += 1
    rows = []
    for (model, faction), (wins, games) in sorted(buckets.items()):
        lo, hi = wilson_interval(wins, games)
        rows.append({
            "model": model, "faction": faction, "games": games, "wins": wins,
            "winrate": round(wins / games, 4) if games else None,
            "ci95": [round(lo, 4), round(hi, 4)],
        })
    return {"game_id": game_id, "rows": rows}
