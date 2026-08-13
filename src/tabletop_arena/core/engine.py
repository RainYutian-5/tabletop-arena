"""Deterministic game engine.

Responsibilities:
- own the event log and the derived global state
- validate every proposed action against the game definition (never trust agents)
- settle valid actions into events; reject invalid ones with reasons
- advance the phase graph; detect victory

The engine never calls an LLM. Free-discretion settlement is delegated to an
Adjudicator port, whose verdicts are still validated here before landing.
"""

from __future__ import annotations

import random
from typing import Any

from pydantic import BaseModel, Field

from tabletop_arena.adjudicator.protocol import Adjudicator, Verdict
from tabletop_arena.core.events import Event, EventLog, Visibility
from tabletop_arena.core.projection import SeatView, project_for_seat
from tabletop_arena.core.state import GameState, SeatState
from tabletop_arena.definition.schema import ActionDef, GameDefinition


class ActionProposal(BaseModel):
    """Structured decision returned by an agent (speech travels alongside)."""

    action_id: str
    params: dict[str, Any] = Field(default_factory=dict)
    speech: str | None = None  # natural-language utterance, goes to a channel
    reasoning: str | None = None  # optional chain-of-thought, stored but never shared


class ActionVerdict(BaseModel):
    accepted: bool
    reason: str = ""
    events: list[Event] = Field(default_factory=list)


class IllegalActionError(ValueError):
    pass


class GameEngine:
    def __init__(
        self,
        definition: GameDefinition,
        num_players: int,
        adjudicator: Adjudicator | None = None,
        seed: int | None = None,
        match_id: str = "",
    ) -> None:
        if not definition.min_players <= num_players <= definition.max_players:
            raise ValueError(
                f"num_players {num_players} outside [{definition.min_players}, {definition.max_players}]"
            )
        self.definition = definition
        self.adjudicator = adjudicator
        self.rng = random.Random(seed)
        self.log = EventLog(match_id or definition.game_id)
        self.state = GameState(
            match_id=self.log.match_id,
            game_id=definition.game_id,
            game_version=definition.version,
            seats=[SeatState(seat_id=i) for i in range(num_players)],
        )
        self._action_usage: dict[tuple[int, str], list[int]] = {}  # (seat, action) -> rounds used
        self._acted_this_phase: set[int] = set()

    # --- setup ---------------------------------------------------------------

    def assign_roles(self, role_assignment: list[str] | None = None) -> None:
        """Assign hidden roles. `role_assignment` overrides random dealing
        (used by fuzz harnesses and reproducible experiments)."""
        if role_assignment is None:
            pool: list[str] = []
            for role in self.definition.roles:
                if isinstance(role.count, int):
                    pool.extend([role.id] * role.count)
            # expression-based counts are resolved by game-specific setup hooks
            if len(pool) < len(self.state.seats):
                pool.extend([self.definition.roles[-1].id] * (len(self.state.seats) - len(pool)))
            self.rng.shuffle(pool)
            role_assignment = pool[: len(self.state.seats)]
        if len(role_assignment) != len(self.state.seats):
            raise ValueError("role assignment length must equal num seats")
        for seat, role_id in zip(self.state.seats, role_assignment):
            role = next(r for r in self.definition.roles if r.id == role_id)
            seat.role = role_id
            seat.faction = role.faction
            self.log.append(
                Event(
                    type="role_assigned",
                    actor=None,
                    payload={"seat": seat.seat_id, "role": role_id, "faction": role.faction},
                    visibility=Visibility(scope="seat", seats=[seat.seat_id]),
                )
            )

    # --- turn loop -------------------------------------------------------------

    def enter_phase(self, phase_id: str) -> None:
        phase = self.definition.phase(phase_id)
        if phase is None:
            raise ValueError(f"unknown phase '{phase_id}'")
        self.state.phase = phase_id
        self._acted_this_phase = set()
        self.log.append(Event(type="phase_enter", phase=phase_id, payload={"round": self.state.round_no}))

    def legal_actions(self, seat_id: int) -> list[ActionDef]:
        """Actions this seat may legally take right now."""
        phase = self.definition.phase(self.state.phase)
        if phase is None:
            return []
        seat = self.state.seat(seat_id)
        if not seat.alive and phase.actor_filter == "alive":
            return []
        result = []
        for action_id in phase.allowed_actions:
            action = self.definition.action(action_id)
            if action is None:
                continue
            if action.roles and seat.role not in action.roles:
                continue
            if action.once_per and seat_id in self._acted_this_phase and action.once_per == "phase":
                continue
            result.append(action)
        return result

    def submit(self, seat_id: int, proposal: ActionProposal, meta: dict[str, Any] | None = None) -> ActionVerdict:
        """Validate and settle one proposed action. The only write path."""
        meta = meta or {}
        phase = self.definition.phase(self.state.phase)
        action = self.definition.action(proposal.action_id)
        if phase is None or action is None or action not in self.legal_actions(seat_id):
            verdict = ActionVerdict(accepted=False, reason="action not legal in current phase for this seat")
            self._record_rejection(seat_id, proposal, verdict.reason, meta)
            return verdict
        try:
            self._validate_params(seat_id, action, proposal)
        except IllegalActionError as exc:
            verdict = ActionVerdict(accepted=False, reason=str(exc))
            self._record_rejection(seat_id, proposal, verdict.reason, meta)
            return verdict

        events: list[Event] = []
        if proposal.speech is not None and phase.speech is not None:
            events.append(self._speech_event(seat_id, phase.speech, proposal.speech))
        if action.adjudicated:
            if self.adjudicator is None:
                verdict = ActionVerdict(accepted=False, reason="action requires adjudicator but none configured")
                self._record_rejection(seat_id, proposal, verdict.reason, meta)
                return verdict
            adjudicator_verdict = self.adjudicator.adjudicate(
                self.definition, self.state, proposal.action_id, seat_id, proposal.params
            )
            meta.update(adjudicator_verdict.meta)
            settled = self._apply_verdict(seat_id, action, adjudicator_verdict, proposal)
            events.extend(self._validate_settlement(settled))
        else:
            events.extend(self._apply_effects(seat_id, action, proposal))

        for event in events:
            event.phase = self.state.phase
            event.meta.update(meta)
            self.log.append(event)
        self._acted_this_phase.add(seat_id)
        self._check_victory()
        return ActionVerdict(accepted=True, events=events)

    def advance(self) -> str | None:
        """Advance the phase graph when a transition condition holds.
        Returns the next phase id, or None if the game ended."""
        if self.state.finished:
            return None
        phase = self.definition.phase(self.state.phase)
        if phase is None:
            return None
        for transition in phase.transitions:
            if self._condition_holds(transition.when):
                if phase.max_rounds is None or self.state.round_no >= phase.max_rounds:
                    pass  # round bookkeeping handled by orchestrator
                self.enter_phase(transition.to)
                return transition.to
        return self.state.phase

    # --- views -----------------------------------------------------------------

    def view_for(self, seat_id: int) -> SeatView:
        return project_for_seat(self.state, self.log, seat_id, self.definition.public_board_keys)

    def god_view(self) -> dict[str, Any]:
        return {
            "state": self.state.model_dump(),
            "events": [e.model_dump() for e in self.log.filter_for(None, None, god_view=True)],
        }

    # --- internals ---------------------------------------------------------------

    def _validate_params(self, seat_id: int, action: ActionDef, proposal: ActionProposal) -> None:
        for param in action.params:
            if param.name not in proposal.params:
                raise IllegalActionError(f"missing param '{param.name}'")
            value = proposal.params[param.name]
            if param.kind == "seat":
                target = int(value)
                if target < 0 or target >= len(self.state.seats):
                    raise IllegalActionError(f"param '{param.name}': seat {target} out of range")
                if param.constraint == "other_alive":
                    if target == seat_id or not self.state.seat(target).alive:
                        raise IllegalActionError(f"param '{param.name}': must target another living seat")
            elif param.kind == "number":
                number = float(value)
                if param.minimum is not None and number < param.minimum:
                    raise IllegalActionError(f"param '{param.name}' below minimum {param.minimum}")
                if param.maximum is not None and number > param.maximum:
                    raise IllegalActionError(f"param '{param.name}' above maximum {param.maximum}")
            elif param.kind == "choice" and param.options and value not in param.options:
                raise IllegalActionError(f"param '{param.name}' must be one of {param.options}")

    def _apply_effects(self, seat_id: int, action: ActionDef, proposal: ActionProposal) -> list[Event]:
        """Apply declarative effect templates. Each effect is a dict like
        {"type": "kill", "target": "$param.target"} - kept minimal here;
        game packs extend via subclassing or effect plugins."""
        events: list[Event] = []
        for effect in action.effects:
            effect_type = effect.get("type", "custom")
            target = proposal.params.get(effect.get("target", "").lstrip("$"), seat_id)
            visibility = Visibility(**effect.get("visibility", {"scope": "public"}))
            if effect_type == "kill" and isinstance(target, int):
                self.state.seat(target).alive = False
            elif effect_type == "revive" and isinstance(target, int):
                self.state.seat(target).alive = True
            elif effect_type == "tag" and isinstance(target, int):
                self.state.seat(target).tags.add(effect.get("tag", ""))
            elif effect_type == "transfer_resource" and isinstance(target, int):
                resource = effect.get("resource", "chips")
                amount = float(proposal.params.get(effect.get("amount", "").lstrip("$"), 0))
                self.state.seat(seat_id).resources[resource] = (
                    self.state.seat(seat_id).resources.get(resource, 0) - amount
                )
                self.state.seat(target).resources[resource] = (
                    self.state.seat(target).resources.get(resource, 0) + amount
                )
            events.append(
                Event(
                    type=effect_type,
                    actor=seat_id,
                    payload={"action": action.id, "target": target, **effect, "params": proposal.params},
                    visibility=visibility,
                )
            )
        if not action.effects:
            events.append(Event(type=action.id, actor=seat_id, payload=dict(proposal.params)))
        return events

    def _apply_verdict(self, seat_id: int, action: ActionDef, verdict: Verdict, proposal: ActionProposal) -> list[Event]:
        """Turn an adjudicator's Verdict into concrete events."""
        events: list[Event] = []
        if not verdict.effects:
            events.append(Event(type=action.id, actor=seat_id, payload=dict(proposal.params)))
            return events
        for effect in verdict.effects:
            effect_type = effect.get("type", action.id)
            try:
                target = int(str(effect.get("target", "$self")).lstrip("$"))
            except (TypeError, ValueError):
                target = seat_id
            visibility = Visibility(**effect.get("visibility", {"scope": "public"}))
            if effect_type == "kill" and isinstance(target, int):
                if 0 <= target < len(self.state.seats):
                    self.state.seat(target).alive = False
            elif effect_type == "revive" and isinstance(target, int):
                if 0 <= target < len(self.state.seats):
                    self.state.seat(target).alive = True
            elif effect_type == "tag" and isinstance(target, int):
                if 0 <= target < len(self.state.seats):
                    self.state.seat(target).tags.add(effect.get("tag", ""))
            events.append(
                Event(
                    type=effect_type,
                    actor=seat_id,
                    payload={"action": action.id, "target": target, **effect, "params": proposal.params},
                    visibility=visibility,
                )
            )
        return events

    def _validate_settlement(self, events: list[Event]) -> list[Event]:
        """Adjudicator output is validated before landing: it may only emit
        known event types and reference existing seats (cannot invent facts)."""
        valid: list[Event] = []
        known_types = {a.id for a in self.definition.actions} | {
            e.get("type") for a in self.definition.actions for e in a.effects
        } | {"kill", "revive", "tag", "transfer_resource", "info", "custom"}
        for event in events:
            if event.type not in known_types:
                continue
            target = event.payload.get("target")
            if isinstance(target, int) and not (0 <= target < len(self.state.seats)):
                continue
            valid.append(event)
        return valid

    def _speech_event(self, seat_id: int, channel_id: str, text: str) -> Event:
        channel = next(c for c in self.definition.channels if c.id == channel_id)
        if channel.max_length:
            text = text[: channel.max_length]
        visibility = Visibility(scope="public")
        if channel.kind == "faction":
            visibility = Visibility(scope="faction", factions=channel.factions)
        elif channel.kind == "moderator":
            visibility = Visibility(scope="moderator")
        return Event(type="speak", actor=seat_id, payload={"channel": channel_id, "text": text}, visibility=visibility)

    def _record_rejection(self, seat_id: int, proposal: ActionProposal, reason: str, meta: dict[str, Any]) -> None:
        self.log.append(
            Event(
                type="action_rejected",
                actor=seat_id,
                phase=self.state.phase,
                payload={"action": proposal.action_id, "reason": reason},
                visibility=Visibility(scope="seat", seats=[seat_id]),
                meta=meta,
            )
        )

    def _condition_holds(self, condition: str) -> bool:
        """Minimal condition evaluator. Full expression support is a
        game-pack concern; the core ships the universal predicates."""
        phase = self.definition.phase(self.state.phase)
        if condition == "all_acted":
            if phase is None:
                return True
            eligible = [
                s.seat_id
                for s in self.state.seats
                if s.alive or phase.actor_filter != "alive"
            ]
            return set(eligible) <= self._acted_this_phase
        if condition == "timeout":
            return False  # timeouts are driven by the orchestrator clock
        return False

    def _check_victory(self) -> None:
        for condition in sorted(self.definition.victory, key=lambda c: -c.priority):
            if self._victory_holds(condition.when):
                self.state.finished = True
                self.state.winners = [condition.faction]
                self.log.append(Event(type="game_over", payload={"winner": condition.faction}))
                return

    def _victory_holds(self, expression: str) -> bool:
        """Minimal victory predicates: 'faction_eliminated:X' / 'count_reached:X>=N'."""
        if expression.startswith("faction_eliminated:"):
            faction = expression.split(":", 1)[1]
            return all(not s.alive for s in self.state.seats if s.faction == faction) and any(
                s.faction == faction for s in self.state.seats
            )
        return False
