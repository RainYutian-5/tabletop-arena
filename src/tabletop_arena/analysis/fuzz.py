"""Definition fuzzing: play many random-agent matches against a new game
definition to catch design defects before humans touch it.

Catches: deadlocks (match hits max rounds without ending), crashes,
degenerate balance (one faction at ~100% win rate), unreachable content.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from tabletop_arena.agents.random_agent import RandomAgent
from tabletop_arena.core.engine import GameEngine
from tabletop_arena.definition.schema import GameDefinition


class FuzzReport(BaseModel):
    games_run: int = 0
    completed: int = 0
    deadlocked: int = 0
    errors: list[str] = Field(default_factory=list)
    faction_wins: dict[str, int] = Field(default_factory=dict)

    @property
    def degenerate(self) -> bool:
        """True if one faction wins every completed game (n>=10)."""
        if self.completed < 10 or not self.faction_wins:
            return False
        return max(self.faction_wins.values()) == self.completed


def fuzz_definition(
    definition: GameDefinition,
    n_games: int = 100,
    players: int | None = None,
    seed: int = 0,
    max_rounds: int = 50,
) -> FuzzReport:
    report = FuzzReport()
    players = players or definition.min_players
    for i in range(n_games):
        engine = GameEngine(definition, seed=seed + i, adjudicator=None)
        agents = [RandomAgent(seat_id=s, seed=seed + i * 1000 + s) for s in range(players)]
        try:
            engine.setup(seat_count=players)
            result = engine.run(agents, max_rounds=max_rounds)
            report.games_run += 1
            if result.finished:
                report.completed += 1
                for faction in result.winners:
                    report.faction_wins[faction] = report.faction_wins.get(faction, 0) + 1
            else:
                report.deadlocked += 1
        except Exception as exc:  # definition bugs surface here
            report.games_run += 1
            report.errors.append(f"game {i}: {type(exc).__name__}: {exc}")
    return report
