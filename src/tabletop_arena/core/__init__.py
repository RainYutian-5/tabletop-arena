"""Deterministic game engine. The engine is the single source of truth;
LLMs never mutate state directly - they propose actions, the engine validates
and settles them into events."""

from tabletop_arena.core.engine import GameEngine
from tabletop_arena.core.events import Event, EventLog
from tabletop_arena.core.projection import project_for_seat
from tabletop_arena.core.state import GameState, SeatState

__all__ = [
    "GameEngine",
    "Event",
    "EventLog",
    "GameState",
    "SeatState",
    "project_for_seat",
]
