"""Human coaching: bounded-time directives injected before a seat decides.

The human is a coach, not a player: within each decision window they may push
at most one directive per coached seat. On timeout, the seat acts uncoached.
Directives are recorded as events (with ids) so analysis can measure the
effect of human intervention.
"""

from __future__ import annotations

import time
import uuid

from pydantic import BaseModel, Field


class CoachDirective(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    seat_id: int
    phase: str
    text: str
    issued_at: float = Field(default_factory=time.time)
    expires_at: float | None = None

    @property
    def expired(self) -> bool:
        return self.expires_at is not None and time.time() > self.expires_at


class CoachingQueue:
    """Latest-directive-wins queue, one slot per seat per phase."""

    def __init__(self) -> None:
        self._slots: dict[tuple[int, str], CoachDirective] = {}

    def push(self, directive: CoachDirective) -> None:
        self._slots[(directive.seat_id, directive.phase)] = directive

    def take(self, seat_id: int, phase: str) -> CoachDirective | None:
        directive = self._slots.pop((seat_id, phase), None)
        if directive is None or directive.expired:
            return None
        return directive
