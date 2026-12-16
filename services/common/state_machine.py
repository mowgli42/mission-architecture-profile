from __future__ import annotations

from typing import Mapping, Sequence


class InvalidTransitionError(ValueError):
    """Raised when a requested state transition is not allowed."""


def assert_allowed_transition(
    transitions: Mapping[str, Sequence[str]],
    *,
    current_state: str,
    target_state: str,
) -> None:
    allowed = set(transitions.get(current_state, ()))
    if target_state not in allowed:
        raise InvalidTransitionError(
            f"Transition {current_state!r} -> {target_state!r} is not allowed "
            f"(allowed: {sorted(allowed) or '∅'})"
        )
