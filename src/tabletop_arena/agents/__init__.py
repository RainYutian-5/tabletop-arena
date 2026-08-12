"""Agent layer: seat agents, model providers, and human coaching.

Contract: the engine hands each seat a projected view + legal action schemas;
the seat returns a structured ActionProposal (plus optional speech). Agents
never see god-view state and never mutate the game directly.
"""

from tabletop_arena.agents.protocol import SeatAgent, AgentDecision, ModelProvider
from tabletop_arena.agents.prompt import build_decision_prompt
from tabletop_arena.agents.coaching import CoachDirective, CoachingQueue
from tabletop_arena.agents.random_agent import RandomAgent

__all__ = [
    "SeatAgent",
    "AgentDecision",
    "ModelProvider",
    "build_decision_prompt",
    "CoachDirective",
    "CoachingQueue",
    "RandomAgent",
]
