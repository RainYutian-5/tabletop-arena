"""Seat agent and model provider contracts.

Every seat is backed by a SeatAgent. A SeatAgent backed by an LLM composes:
  prompt = persona + private info + projected history + phase instruction
           + optional human coach directive
  output = ActionProposal (structured) + speech (natural language)

Providers are pluggable per seat - mixed-model tables are a first-class
feature, so the provider interface must stay minimal and uniform.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from tabletop_arena.core.engine import ActionProposal
from tabletop_arena.core.projection import SeatView
from tabletop_arena.definition.schema import ActionDef


class AgentDecision(BaseModel):
    proposal: ActionProposal
    meta: dict[str, Any] = Field(default_factory=dict)
    # meta must carry at least: model_id, prompt_snapshot, tokens, latency_ms


@runtime_checkable
class ModelProvider(Protocol):
    """Uniform interface over any LLM backend (OpenAI, Anthropic, local...)."""

    model_id: str

    def complete(self, prompt: str, *, json_schema: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
        """Return (completion_text, call_meta). call_meta: tokens, latency_ms, raw."""
        ...


@runtime_checkable
class SeatAgent(Protocol):
    """Anything that can occupy a seat and decide."""

    seat_id: int

    def decide(
        self,
        view: SeatView,
        legal_actions: list[ActionDef],
        coach_directive: str | None = None,
    ) -> AgentDecision: ...
