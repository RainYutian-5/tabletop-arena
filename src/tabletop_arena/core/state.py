"""Match state: derived by reducing events, never mutated directly by agents."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SeatState(BaseModel):
    seat_id: int
    occupant: str = "agent"  # "agent" | "human"
    role: str | None = None  # hidden role id from the game definition
    faction: str | None = None
    alive: bool = True
    hand: list[dict[str, Any]] = Field(default_factory=list)
    resources: dict[str, float] = Field(default_factory=dict)  # chips, tokens...
    tags: set[str] = Field(default_factory=set)  # poisoned, protected, silenced...
    model_config_extra: dict[str, Any] = Field(default_factory=dict)


class GameState(BaseModel):
    """Global (god-view) state. Seats receive only projections of this."""

    match_id: str
    game_id: str
    game_version: str
    phase: str = ""
    round_no: int = 0
    seats: list[SeatState] = Field(default_factory=list)
    deck: list[dict[str, Any]] = Field(default_factory=list)
    board: dict[str, Any] = Field(default_factory=dict)  # game-specific shared state
    finished: bool = False
    winners: list[str] = Field(default_factory=list)  # factions or seat ids

    def seat(self, seat_id: int) -> SeatState:
        return self.seats[seat_id]
