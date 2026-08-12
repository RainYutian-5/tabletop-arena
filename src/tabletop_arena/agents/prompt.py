"""Prompt assembly for LLM seat agents.

The prompt is assembled exclusively from the seat's projected view - private
info enters only via own_role/own_faction/own_hand, never via god-view data.
The assembled prompt is snapshotted into decision meta for reproducibility.
"""

from __future__ import annotations

import json

from tabletop_arena.core.projection import SeatView
from tabletop_arena.definition.schema import ActionDef, GameDefinition


def build_decision_prompt(
    definition: GameDefinition,
    view: SeatView,
    legal_actions: list[ActionDef],
    coach_directive: str | None = None,
    persona: str | None = None,
) -> str:
    role = next((r for r in definition.roles if r.id == view.own_role), None)
    action_schemas = [
        {
            "id": a.id,
            "params": [
                {"name": p.name, "kind": p.kind, "options": p.options or None} for p in a.params
            ],
            "produces_speech": a.produces_speech,
        }
        for a in legal_actions
    ]
    sections = [
        f"You are playing {definition.title or definition.game_id}.",
        persona or "Play to win. Deceive when your role demands it; never reveal private information accidentally.",
        f"Your seat: {view.seat_id}. Your role: {view.own_role} (faction: {view.own_faction}).",
        f"Role rules: {role.description if role else ''}",
        f"Phase: {view.phase}, round {view.round_no}. Alive seats: {view.alive_seats}.",
        "History you are allowed to know:",
        json.dumps(view.visible_events, ensure_ascii=False, indent=None),
        f"Legal actions now: {json.dumps(action_schemas, ensure_ascii=False)}",
    ]
    if coach_directive:
        sections.append(
            "Your human coach instructs: "
            + coach_directive
            + "\nFollow the instruction unless it is impossible or clearly losing."
        )
    sections.append(
        'Respond with JSON: {"action_id": ..., "params": {...}, "speech": "..."}'
    )
    return "\n\n".join(s for s in sections if s)
