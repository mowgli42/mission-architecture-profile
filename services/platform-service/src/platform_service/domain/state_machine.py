from __future__ import annotations

# Normative platform availability (see SERVICE.md).
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "AVAILABLE": ("ASSIGNED", "UNAVAILABLE"),
    "ASSIGNED": ("AVAILABLE", "UNAVAILABLE"),
    "UNAVAILABLE": ("AVAILABLE",),
}

INITIAL_STATE = "AVAILABLE"
