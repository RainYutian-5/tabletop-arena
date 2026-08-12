"""Persistence: event-sourced storage.

Matches and events are stored as an append-only event log (SQLite by
default). Any match can be fully replayed from its event stream; analysis
queries slice the same stream. Prompt snapshots and model versions are
stored on events so historical decisions remain reproducible.
"""

from tabletop_arena.persistence.store import MatchStore
from tabletop_arena.persistence.replay import replay_match

__all__ = ["MatchStore", "replay_match"]
