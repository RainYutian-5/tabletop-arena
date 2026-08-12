"""Per-seat visibility projection.

An agent must never receive the god-view state. The projection is built from
the event stream filtered by that seat's visibility, so information asymmetry
is enforced structurally rather than by prompt discipline.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from tabletop_arena.core.events import EventLog
from tabletop_arena.core.state import GameState


class SeatView(BaseModel):
    """What one seat is allowed to know right now."""

    seat_id: int
    phase: str
    round_no: int
    own_role: str | None = None
    own_faction: str | None = None
    own_hand: list[dict[str, Any]] = Field(default_factory=list)
    own_resources: dict[str, float] = Field(default_factory=dict)
    public_board: dict[str, Any] = Field(default_factory=dict)
    alive_seats: list[int] = Field(default_factory=list)
    visible_events: list[dict[str, Any]] = Field(default_factory=list)


def project_for_seat(
    state: GameState,
    log: EventLog,
    seat_id: int,
    public_board_keys: list[str] | None = None,
) -> SeatView:
    """Build the view for one seat from the filtered event stream."""
    seat = state.seat(seat_id)
    keys = public_board_keys or []
    visible = log.filter_for(seat_id=seat_id, faction=seat.faction)
    return SeatView(
        seat_id=seat_id,
        phase=state.phase,
        round_no=state.round_no,
        own_role=seat.role,
        own_faction=seat.faction,
        own_hand=list(seat.hand),
        own_resources=dict(seat.resources),
        public_board={k: v for k, v in state.board.items() if k in keys},
        alive_seats=[s.seat_id for s in state.seats if s.alive],
        visible_events=[
            {"seq": e.seq, "phase": e.phase, "actor": e.actor, "type": e.type, "payload": e.payload}
            for e in visible
        ],
    )
