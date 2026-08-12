"""Event sourcing primitives.

Everything that happens in a match is an Event. Global state is the reduction
of the full event stream; each seat's perceived reality is the reduction of
the stream filtered through that seat's visibility rules.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Iterator

from pydantic import BaseModel, Field


class Visibility(BaseModel):
    """Who is allowed to see an event.

    scope:
      public        - everyone, including spectators
      seat          - only seats listed in `seats`
      faction       - only seats whose faction is in `factions`
      moderator     - only the adjudicator / god view
    """

    scope: str = "public"
    seats: list[int] = Field(default_factory=list)
    factions: list[str] = Field(default_factory=list)

    def visible_to(self, seat_id: int | None, faction: str | None, god_view: bool = False) -> bool:
        if god_view or self.scope == "public":
            return True
        if self.scope == "moderator":
            return False
        if self.scope == "seat" and seat_id is not None:
            return seat_id in self.seats
        if self.scope == "faction" and faction is not None:
            return faction in self.factions
        return False


class Event(BaseModel):
    """A single immutable fact in a match."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    match_id: str = ""
    seq: int = 0  # monotonic per match, assigned by the engine
    timestamp: float = Field(default_factory=time.time)
    phase: str = ""  # phase in which the event occurred
    actor: int | None = None  # seat id, None = engine/system
    type: str = ""  # e.g. "speak", "vote", "kill", "deal_card", "phase_enter"
    payload: dict[str, Any] = Field(default_factory=dict)
    visibility: Visibility = Field(default_factory=Visibility)
    # provenance for analysis & replay (R6)
    meta: dict[str, Any] = Field(default_factory=dict)
    # meta may carry: model_id, prompt_snapshot, tokens, latency_ms, retries,
    # adjudicator_verdict, human_directive_id, ...


class EventLog:
    """Append-only in-memory event stream for one match."""

    def __init__(self, match_id: str) -> None:
        self.match_id = match_id
        self._events: list[Event] = []

    def append(self, event: Event) -> Event:
        event.match_id = self.match_id
        event.seq = len(self._events)
        self._events.append(event)
        return event

    def __iter__(self) -> Iterator[Event]:
        return iter(self._events)

    def __len__(self) -> int:
        return len(self._events)

    def filter_for(self, seat_id: int | None, faction: str | None, god_view: bool = False) -> list[Event]:
        return [e for e in self._events if e.visibility.visible_to(seat_id, faction, god_view)]
