"""Deterministic rules-based adjudicator: the default.

Simply adopts the action's declared effects. Used whenever the definition
says adjudicator="rules" or an adjudicated action's effects fully suffice.
"""

from __future__ import annotations

from typing import Any

from tabletop_arena.adjudicator.protocol import Verdict


class RulesAdjudicator:
    def adjudicate(
        self,
        definition: Any,
        state: Any,
        action_id: str,
        actor: int | None,
        params: dict[str, Any],
    ) -> Verdict:
        action = definition.action(action_id)
        effects = list(action.effects) if action else []
        return Verdict(effects=effects, rationale="declared effects", meta={"adjudicator": "rules"})
