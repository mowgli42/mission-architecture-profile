from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from debrief.journal import SharedEventJournal


@dataclass(frozen=True)
class ReconstructedEntityState:
    """Factual state derived purely from recorded state-transition events."""

    entity_type: str
    entity_id: str
    current_state: str
    last_event_id: str
    last_occurred_at: str
    owning_service: str
    transition_count: int


@dataclass(frozen=True)
class DebriefReport:
    """
    Strictly separates recorded historical facts from optional analytical commentary
    in compliance with MAP Principle 5 (No unprovable debrief conclusions).
    """

    recorded_timeline: list[dict[str, Any]]
    reconstructed_entities: dict[str, ReconstructedEntityState]
    causal_links: list[tuple[str, str]]
    analytical_commentary: list[str] = field(default_factory=list)


def reconstruct_from_events(events: Sequence[dict[str, Any]]) -> DebriefReport:
    """
    Pure, deterministic reconstruction from a sequence of ordered events.
    """
    reconstructed: dict[str, ReconstructedEntityState] = {}
    causal_links: list[tuple[str, str]] = []
    seen_event_ids = {e["event_id"] for e in events if "event_id" in e}

    for event in events:
        event_id = event["event_id"]
        causation_id = event.get("causation_id")
        if causation_id and causation_id in seen_event_ids:
            causal_links.append((causation_id, event_id))

        entity = event.get("entity") or {}
        entity_type = entity.get("type") or event.get("entity_type", "Unknown")
        entity_id = entity.get("id") or event.get("entity_id", "unknown")
        key = f"{entity_type}:{entity_id}"

        transition = event.get("transition") or {}
        to_state = transition.get("to") or event.get("to_state", "UNKNOWN")
        producer = event.get("producer") or event.get("service", "unknown")

        prev = reconstructed.get(key)
        reconstructed[key] = ReconstructedEntityState(
            entity_type=entity_type,
            entity_id=entity_id,
            current_state=to_state,
            last_event_id=event_id,
            last_occurred_at=event["occurred_at"],
            owning_service=producer,
            transition_count=(prev.transition_count + 1) if prev else 1,
        )

    return DebriefReport(
        recorded_timeline=list(events),
        reconstructed_entities=reconstructed,
        causal_links=causal_links,
        analytical_commentary=[],
    )


def reconstruct_from_journal(
    journal: SharedEventJournal,
    *,
    correlation_id: str | None = None,
) -> DebriefReport:
    """Consumes the cross-service SharedEventJournal to build a unified debrief."""
    ordered_events = journal.timeline(correlation_id=correlation_id)
    return reconstruct_from_events(ordered_events)
