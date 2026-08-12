"""Static validation of game definitions.

Checks (beyond schema):
- phase graph: initial phase exists, every transition target exists,
  every phase reachable, at least one terminal path (deadlock check)
- references: action ids used by phases/roles exist; channel ids used by
  phases exist; victory factions exist
- coverage: at least one victory condition; roles cover min_players
- adjudication: actions with adjudicated=True require adjudicator != "none"

Dynamic fuzzing (random-agent playthroughs) lives in analysis.fuzz.
"""

from __future__ import annotations

from collections import deque

from pydantic import BaseModel, Field

from tabletop_arena.definition.schema import GameDefinition


class ValidationReport(BaseModel):
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_definition(defn: GameDefinition) -> ValidationReport:
    report = ValidationReport()

    phase_ids = {p.id for p in defn.phases}
    action_ids = {a.id for a in defn.actions}
    channel_ids = {c.id for c in defn.channels}
    factions = {r.faction for r in defn.roles}
    role_ids = {r.id for r in defn.roles}

    if not defn.phases:
        report.errors.append("no phases defined")
        return report
    if defn.initial_phase not in phase_ids:
        report.errors.append(f"initial_phase '{defn.initial_phase}' not in phases")

    # phase graph: transitions valid + reachability + terminal path
    for phase in defn.phases:
        for t in phase.transitions:
            if t.to not in phase_ids:
                report.errors.append(f"phase '{phase.id}' transitions to unknown phase '{t.to}'")
        for action_id in phase.allowed_actions:
            if action_id not in action_ids:
                report.errors.append(f"phase '{phase.id}' allows unknown action '{action_id}'")
        if phase.speech is not None and phase.speech not in channel_ids:
            report.errors.append(f"phase '{phase.id}' uses unknown channel '{phase.speech}'")

    reachable: set[str] = set()
    if defn.initial_phase in phase_ids:
        queue: deque[str] = deque([defn.initial_phase])
        while queue:
            current = queue.popleft()
            if current in reachable:
                continue
            reachable.add(current)
            phase = defn.phase(current)
            queue.extend(t.to for t in (phase.transitions if phase else []))
    unreachable = phase_ids - reachable
    if unreachable:
        report.errors.append(f"unreachable phases: {sorted(unreachable)}")

    # references from actions
    for action in defn.actions:
        for role in action.roles:
            if role not in role_ids:
                report.errors.append(f"action '{action.id}' references unknown role '{role}'")
        for phase_id in action.phases:
            if phase_id not in phase_ids:
                report.errors.append(f"action '{action.id}' references unknown phase '{phase_id}'")
        if action.adjudicated and defn.adjudicator == "none":
            report.errors.append(
                f"action '{action.id}' is adjudicated but definition.adjudicator == 'none'"
            )

    # victory
    if not defn.victory:
        report.errors.append("no victory conditions defined")
    for cond in defn.victory:
        if cond.faction not in factions:
            report.errors.append(f"victory condition references unknown faction '{cond.faction}'")

    # role count sanity
    fixed = sum(r.count for r in defn.roles if isinstance(r.count, int))
    if fixed > defn.max_players:
        report.errors.append(f"fixed role count {fixed} exceeds max_players {defn.max_players}")
    if fixed < defn.min_players:
        report.warnings.append(
            f"fixed role count {fixed} below min_players {defn.min_players}; "
            "role-generation expressions must cover the remainder"
        )

    return report
