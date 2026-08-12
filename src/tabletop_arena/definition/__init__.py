"""Game definition layer: declarative DSL for describing any tabletop game.

A game is a versioned YAML/JSON document with five sections:
  roles     - seats, roles, factions, role-generation rules
  phases    - the phase graph (finite state machine with cycles)
  actions   - action sets with preconditions, target constraints, effects
  channels  - communication rules (broadcast / faction / whisper / silence)
  victory   - win conditions as expressions

Free-discretion points are declared explicitly and delegated to the
adjudicator layer (rules engine or LLM storyteller).
"""

from tabletop_arena.definition.schema import (
    ActionDef,
    ChannelDef,
    GameDefinition,
    PhaseDef,
    RoleDef,
    VictoryCondition,
)
from tabletop_arena.definition.loader import load_definition
from tabletop_arena.definition.validator import validate_definition, ValidationReport

__all__ = [
    "ActionDef",
    "ChannelDef",
    "GameDefinition",
    "PhaseDef",
    "RoleDef",
    "VictoryCondition",
    "load_definition",
    "validate_definition",
    "ValidationReport",
]
