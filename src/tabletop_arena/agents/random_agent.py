"""Random baseline agent - used by fuzz harnesses, definition validation,
and engine tests. Needs no model."""

from __future__ import annotations

import random

from tabletop_arena.agents.protocol import AgentDecision
from tabletop_arena.core.engine import ActionProposal
from tabletop_arena.core.projection import SeatView
from tabletop_arena.definition.schema import ActionDef


class RandomAgent:
    def __init__(self, seat_id: int, seed: int | None = None) -> None:
        self.seat_id = seat_id
        self.rng = random.Random(seed)

    def decide(
        self,
        view: SeatView,
        legal_actions: list[ActionDef],
        coach_directive: str | None = None,
    ) -> AgentDecision:
        action = self.rng.choice(legal_actions) if legal_actions else None
        if action is None:
            return AgentDecision(proposal=ActionProposal(action_id="pass"), meta={"agent": "random"})
        params = {}
        for param in action.params:
            if param.kind == "seat":
                candidates = [s for s in view.alive_seats if s != view.seat_id]
                if candidates:
                    params[param.name] = self.rng.choice(candidates)
            elif param.kind == "choice" and param.options:
                params[param.name] = self.rng.choice(param.options)
            elif param.kind == "number":
                lo = param.minimum if param.minimum is not None else 0
                hi = param.maximum if param.maximum is not None else lo + 10
                params[param.name] = self.rng.uniform(lo, hi)
            elif param.kind == "text":
                params[param.name] = ""
        speech = "..." if action.produces_speech else None
        return AgentDecision(
            proposal=ActionProposal(action_id=action.id, params=params, speech=speech),
            meta={"agent": "random"},
        )
