"""Analysis: match analytics, model evaluation, definition fuzzing.

- metrics: per-match aggregates (cost, latency, intervention effects)
- evaluation: cross-model win-rate matrices with confidence intervals,
  corrected for asymmetric role assignment (TrueSkill-style is pluggable)
- fuzz: random-agent playthroughs to smoke-test new game definitions
  (deadlocks, degenerate win rates) before humans play them
"""

from tabletop_arena.analysis.metrics import match_metrics
from tabletop_arena.analysis.evaluation import winrate_matrix
from tabletop_arena.analysis.fuzz import fuzz_definition, FuzzReport

__all__ = ["match_metrics", "winrate_matrix", "fuzz_definition", "FuzzReport"]
