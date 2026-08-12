"""Declarative game definition schema (the DSL).

Design principles:
- Pure declarative config must be able to express Werewolf, Avalon,
  One Night Werewolf and Poker without scripting (acceptance line).
- Anything it cannot express is delegated to a declared adjudicator point,
  never hacked into the engine.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class RoleDef(BaseModel):
    id: str
    faction: str
    count: int | str = 1  # int or expression like "players // 4"
    description: str = ""  # natural-language rule text, injected into agent prompts
    abilities: list[str] = Field(default_factory=list)  # action ids this role may use


class PhaseTransition(BaseModel):
    to: str
    when: str  # condition expression, e.g. "all_acted" | "majority_reached" | "timeout" | "count>=N"


class PhaseDef(BaseModel):
    id: str
    kind: Literal["simultaneous", "sequential", "voting", "discussion", "adjudicated"] = "simultaneous"
    actor_filter: str = "alive"  # seat filter expression: who may act in this phase
    allowed_actions: list[str] = Field(default_factory=list)
    speech: str | None = None  # channel id usable this phase, None = silence
    timeout_seconds: float | None = None  # also bounds human coaching windows
    max_rounds: int | None = None
    transitions: list[PhaseTransition] = Field(default_factory=list)


class ActionParam(BaseModel):
    name: str
    kind: Literal["seat", "seats", "number", "choice", "text"] = "seat"
    constraint: str = ""  # expression over state, e.g. "target != self and alive(target)"
    options: list[str] = Field(default_factory=list)  # for kind=choice
    minimum: float | None = None  # for kind=number (e.g. poker bet sizing)
    maximum: float | None = None


class ActionDef(BaseModel):
    """One legal action type. Effects are declarative event templates;
    `adjudicated=True` means settlement is delegated to the adjudicator."""

    id: str
    roles: list[str] = Field(default_factory=list)  # empty = any role
    phases: list[str] = Field(default_factory=list)  # phases where legal
    params: list[ActionParam] = Field(default_factory=list)
    produces_speech: bool = False
    once_per: Literal["phase", "round", "game"] | None = None
    effects: list[dict[str, Any]] = Field(default_factory=list)
    adjudicated: bool = False  # free discretion point (e.g. storyteller)


class ChannelDef(BaseModel):
    id: str
    kind: Literal["broadcast", "faction", "whisper", "moderator"] = "broadcast"
    factions: list[str] = Field(default_factory=list)  # for kind=faction
    max_length: int | None = None
    leak_check: Literal["rule", "llm", "none"] = "rule"  # private-info leak detection


class VictoryCondition(BaseModel):
    faction: str  # which faction wins when `when` holds
    when: str  # expression over state, e.g. "count_alive(faction='wolf') == 0"
    priority: int = 0  # higher wins if several hold simultaneously


class GameDefinition(BaseModel):
    """A complete, versioned, loadable game."""

    game_id: str
    version: str = "0.1.0"
    title: str = ""
    min_players: int = 4
    max_players: int = 20
    roles: list[RoleDef] = Field(default_factory=list)
    initial_phase: str = ""
    phases: list[PhaseDef] = Field(default_factory=list)
    actions: list[ActionDef] = Field(default_factory=list)
    channels: list[ChannelDef] = Field(default_factory=list)
    victory: list[VictoryCondition] = Field(default_factory=list)
    adjudicator: Literal["none", "rules", "llm"] = "none"
    public_board_keys: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)

    def phase(self, phase_id: str) -> PhaseDef | None:
        return next((p for p in self.phases if p.id == phase_id), None)

    def action(self, action_id: str) -> ActionDef | None:
        return next((a for a in self.actions if a.id == action_id), None)
