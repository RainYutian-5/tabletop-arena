"""Adjudicator layer: settles actions whose effects cannot be expressed
declaratively (e.g. Blood on the Clocktower storyteller discretion).

Contract: adjudicators receive god-view state + rule text, and return
structured verdicts. The engine always validates verdicts for legality
(an adjudicator cannot invent cards, revive the dead, etc.).
"""

from tabletop_arena.adjudicator.protocol import Adjudicator, Verdict
from tabletop_arena.adjudicator.rules import RulesAdjudicator
from tabletop_arena.adjudicator.llm import LLMAdjudicator

__all__ = ["Adjudicator", "Verdict", "RulesAdjudicator", "LLMAdjudicator"]
