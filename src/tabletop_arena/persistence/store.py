"""SQLite event store. Schema is game-agnostic: game-specific data lives
inside the JSON payload of each event, so new games need no migrations.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Iterator

from tabletop_arena.core.events import Event

_SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (
    match_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL,
    game_version TEXT NOT NULL,
    definition_json TEXT NOT NULL,
    config_json TEXT NOT NULL,
    started_at REAL NOT NULL,
    finished_at REAL,
    winners_json TEXT
);
CREATE TABLE IF NOT EXISTS events (
    match_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    event_json TEXT NOT NULL,
    PRIMARY KEY (match_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_events_type ON events (json_extract(event_json, '$.type'));
CREATE INDEX IF NOT EXISTS idx_matches_game ON matches (game_id, game_version);
"""


class MatchStore:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db = sqlite3.connect(str(db_path))
        self.db.executescript(_SCHEMA)

    def create_match(self, game_id: str, game_version: str, definition_json: str, config: dict[str, Any]) -> str:
        match_id = uuid.uuid4().hex
        self.db.execute(
            "INSERT INTO matches VALUES (?,?,?,?,?,?,?,?)",
            (match_id, game_id, game_version, definition_json, json.dumps(config), time.time(), None, None),
        )
        self.db.commit()
        return match_id

    def append_event(self, event: Event) -> None:
        self.db.execute(
            "INSERT INTO events VALUES (?,?,?)",
            (event.match_id, event.seq, event.model_dump_json()),
        )
        self.db.commit()

    def finish_match(self, match_id: str, winners: list[str]) -> None:
        self.db.execute(
            "UPDATE matches SET finished_at=?, winners_json=? WHERE match_id=?",
            (time.time(), json.dumps(winners), match_id),
        )
        self.db.commit()

    def iter_events(self, match_id: str) -> Iterator[Event]:
        rows = self.db.execute(
            "SELECT event_json FROM events WHERE match_id=? ORDER BY seq", (match_id,)
        )
        for (event_json,) in rows:
            yield Event.model_validate_json(event_json)

    def get_match(self, match_id: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM matches WHERE match_id=?", (match_id,)).fetchone()
        if row is None:
            return None
        return {
            "match_id": row[0], "game_id": row[1], "game_version": row[2],
            "definition_json": row[3], "config": json.loads(row[4]),
            "started_at": row[5], "finished_at": row[6],
            "winners": json.loads(row[7]) if row[7] else None,
        }

    def list_matches(self, game_id: str | None = None) -> list[dict[str, Any]]:
        if game_id:
            rows = self.db.execute(
                "SELECT match_id, game_id, game_version, started_at, finished_at, winners_json "
                "FROM matches WHERE game_id=? ORDER BY started_at DESC", (game_id,)
            )
        else:
            rows = self.db.execute(
                "SELECT match_id, game_id, game_version, started_at, finished_at, winners_json "
                "FROM matches ORDER BY started_at DESC"
            )
        return [
            {"match_id": r[0], "game_id": r[1], "game_version": r[2],
             "started_at": r[3], "finished_at": r[4],
             "winners": json.loads(r[5]) if r[5] else None}
            for r in rows
        ]

    def close(self) -> None:
        self.db.close()
