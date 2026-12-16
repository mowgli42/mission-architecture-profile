from __future__ import annotations

# Normative task lifecycle (see SERVICE.md).
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "PLANNED": ("ASSIGNED", "CANCELLED"),
    "ASSIGNED": ("ACCEPTED", "CANCELLED"),
    "ACCEPTED": ("IN_PROGRESS", "CANCELLED"),
    "IN_PROGRESS": ("COMPLETED", "BLOCKED", "CANCELLED"),
    "BLOCKED": ("IN_PROGRESS", "CANCELLED"),
    "COMPLETED": (),
    "CANCELLED": (),
}

INITIAL_STATE = "PLANNED"
