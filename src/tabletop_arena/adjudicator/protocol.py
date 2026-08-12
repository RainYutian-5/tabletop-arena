"""Adjudicator contract."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class Verdict(BaseModel):
    """A proposed settlement of an adjudicated action.

    effects use the same declarative templates as ActionDef.effects;
    the engine validates and applies them exactly like rule-driven effects.
    """

    effects: list[dict[str, Any]] = Field(default_factory=list)
    rationale: str = ""  # kept in event meta for auditability
    meta: dict[str, Any] = Field(default_factory=dict)


@runtime_checkable
class Adjudicator(Protocol):
    def adjudicate(
        self,
        definition: Any,  # GameDefinition
        state: Any,  # god-view GameState
        action_id: str,
        actor: int | None,
        params: dict[str, Any],
    ) -> Verdict: ...
