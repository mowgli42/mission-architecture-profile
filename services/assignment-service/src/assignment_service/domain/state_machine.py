from __future__ import annotations

# Normative assignment lifecycle (see SERVICE.md).
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "REQUESTED": ("ASSIGNED", "CANCELLED"),
    "ASSIGNED": ("RELEASED", "CANCELLED"),
    "RELEASED": (),
    "CANCELLED": (),
}

INITIAL_STATE = "REQUESTED"
