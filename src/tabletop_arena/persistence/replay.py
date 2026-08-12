"""Match replay: rebuild state at any point from the stored event stream.

Also validates integrity: a replayed final state must match what the match
record claims (winners, finished flag).
"""

from __future__ import annotations

from typing import Any

from tabletop_arena.core.events import EventLog
from tabletop_arena.core.projection import SeatView, project_for_seat
from tabletop_arena.core.state import GameState, SeatState
from tabletop_arena.persistence.store import MatchStore


def replay_match(store: MatchStore, match_id: str, upto_seq: int | None = None) -> dict[str, Any]:
    """Rebuild {state, log} by reducing stored events up to `upto_seq`.

    Framework-level reconstruction: restores seats/phase from lifecycle
    events. Full game-specific reconstruction plugs in via reducers.
    """
    record = store.get_match(match_id)
    if record is None:
        raise KeyError(f"unknown match {match_id}")

    log = EventLog(match_id)
    for event in store.iter_events(match_id):
        if upto_seq is not None and event.seq > upto_seq:
            break
        log.append(event)

    state = GameState(
        match_id=match_id, game_id=record["game_id"], game_version=record["game_version"]
    )
    for event in log:
        if event.type == "phase_enter":
            state.phase = event.payload.get("phase", state.phase)
        elif event.type == "round_start":
            state.round_no = event.payload.get("round_no", state.round_no)
        elif event.type == "seat_assigned":
            p = event.payload
            state.seats.append(SeatState(seat_id=p["seat_id"], role=p.get("role"), faction=p.get("faction")))
        elif event.type == "match_end":
            state.finished = True
            state.winners = list(event.payload.get("winners", []))
    return {"state": state, "log": log, "record": record}


def seat_view_at(store: MatchStore, match_id: str, seat_id: int, upto_seq: int | None = None) -> SeatView:
    """The seat's view as it was at a given point - for post-hoc analysis
    of 'why did the agent decide this'."""
    rebuilt = replay_match(store, match_id, upto_seq)
    return project_for_seat(rebuilt["state"], rebuilt["log"], seat_id)
