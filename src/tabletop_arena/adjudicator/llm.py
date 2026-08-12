"""LLM adjudicator (e.g. AI storyteller for Blood on the Clocktower).

Input: god-view state + role/rule text. Output: a structured Verdict.
The engine validates every effect for legality before applying it, so a
hallucinating storyteller degrades to a rules fallback rather than
corrupting the match.
"""

from __future__ import annotations

import json
from typing import Any

from tabletop_arena.adjudicator.protocol import Verdict


class LLMAdjudicator:
    def __init__(self, provider: Any, fallback: Any | None = None) -> None:
        self.provider = provider  # ModelProvider
        self.fallback = fallback  # optional deterministic Adjudicator

    def adjudicate(
        self,
        definition: Any,
        state: Any,
        action_id: str,
        actor: int | None,
        params: dict[str, Any],
    ) -> Verdict:
        action = definition.action(action_id)
        prompt = self._build_prompt(definition, state, action, actor, params)
        try:
            text, meta = self.provider.complete(prompt, json_schema=Verdict.model_json_schema())
            data = json.loads(text)
            verdict = Verdict.model_validate(data)
            verdict.meta.update({"adjudicator": "llm", "model_id": self.provider.model_id, **meta})
            return verdict
        except Exception:
            if self.fallback is not None:
                verdict = self.fallback.adjudicate(definition, state, action_id, actor, params)
                verdict.meta["adjudicator_fallback"] = True
                return verdict
            raise

    @staticmethod
    def _build_prompt(definition: Any, state: Any, action: Any, actor: int | None, params: dict) -> str:
        roles_text = "\n".join(f"- {r.id} ({r.faction}): {r.description}" for r in definition.roles)
        state_json = state.model_dump_json()
        return (
            f"You are the storyteller of {definition.title or definition.game_id}. "
            "Settle the following action fairly, obeying the rule text. "
            "You have discretion only where the rules grant it.\n\n"
            f"Roles and rules:\n{roles_text}\n\n"
            f"Full state (god view, never leak it): {state_json}\n\n"
            f"Action to settle: {action.id if action else action_id}, actor seat {actor}, "
            f"params {json.dumps(params, ensure_ascii=False)}\n\n"
            'Respond with JSON: {"effects": [...], "rationale": "..."}'
        )
