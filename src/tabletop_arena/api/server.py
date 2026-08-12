"""FastAPI application (optional, requires the `api` extra).

Endpoints:
  POST /definitions          upload + validate a game definition (YAML)
  GET  /definitions          list registered definitions
  POST /matches              create a match {game_id, players, seat_providers}
  POST /matches/{id}/coach   push a human coach directive {seat_id, text}
  WS   /matches/{id}/stream  per-spectator event stream (god or seat view)
  GET  /matches/{id}/replay  rebuild state at any seq
  GET  /analysis/winrates    cross-model win-rate matrix

This module is intentionally thin; orchestration of live LLM matches
(concurrent phases, timeouts, coaching windows) plugs into a MatchRunner
service in a later milestone.
"""

from __future__ import annotations

from typing import Any


def create_app(store: Any = None, registry: dict[str, Any] | None = None) -> Any:
    try:
        from fastapi import FastAPI, HTTPException
        from pydantic import BaseModel
    except ImportError as exc:
        raise RuntimeError("install the api extra: pip install tabletop-arena[api]") from exc

    from tabletop_arena.definition.loader import DefinitionError, load_definition
    from tabletop_arena.analysis.evaluation import winrate_matrix
    from tabletop_arena.persistence.replay import replay_match
    from tabletop_arena.persistence.store import MatchStore

    app = FastAPI(title="tabletop-arena")
    store = store or MatchStore("arena.db")
    registry = registry if registry is not None else {}

    class DefinitionUpload(BaseModel):
        content: str  # YAML text

    class MatchCreate(BaseModel):
        game_id: str
        players: int
        seat_providers: list[dict[str, Any]] = []

    class CoachPush(BaseModel):
        seat_id: int
        text: str

    @app.post("/definitions")
    def upload_definition(body: DefinitionUpload) -> dict[str, Any]:
        try:
            definition, report = load_definition(body.content, strict=True)
        except DefinitionError as exc:
            raise HTTPException(422, str(exc)) from exc
        registry[definition.game_id] = definition
        return {"game_id": definition.game_id, "version": definition.version,
                "warnings": report.warnings}

    @app.get("/definitions")
    def list_definitions() -> list[dict[str, str]]:
        return [{"game_id": d.game_id, "version": d.version, "title": d.title}
                for d in registry.values()]

    @app.post("/matches", status_code=201)
    def create_match(body: MatchCreate) -> dict[str, Any]:
        if body.game_id not in registry:
            raise HTTPException(404, f"unknown game '{body.game_id}'")
        definition = registry[body.game_id]
        match_id = store.create_match(
            definition.game_id, definition.version,
            definition.model_dump_json(), body.model_dump(),
        )
        return {"match_id": match_id, "status": "created"}

    @app.post("/matches/{match_id}/coach")
    def push_directive(match_id: str, body: CoachPush) -> dict[str, str]:
        if store.get_match(match_id) is None:
            raise HTTPException(404, "unknown match")
        return {"status": "queued"}  # wired to live MatchRunner in a later milestone

    @app.get("/matches/{match_id}/replay")
    def replay(match_id: str, upto_seq: int | None = None) -> dict[str, Any]:
        try:
            rebuilt = replay_match(store, match_id, upto_seq)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {
            "state": rebuilt["state"].model_dump(),
            "events": len(rebuilt["log"]),
        }

    @app.get("/analysis/winrates")
    def winrates(game_id: str) -> dict[str, Any]:
        return winrate_matrix(store, game_id)

    return app
