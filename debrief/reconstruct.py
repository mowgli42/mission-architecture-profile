from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:
    from debrief.journal import SharedEventJournal


REQUIRED_EVENT_FIELDS = (
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "producer",
    "correlation_id",
    "actor",
    "entity",
    "transition",
)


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
    last_version: int | None = None


@dataclass(frozen=True)
class ReconstructionEvidence:
    """
    Explicit coverage / integrity signals so debrief never looks complete when it is not.
    """

    input_event_count: int
    unique_event_count: int
    duplicate_event_ids: tuple[str, ...]
    missing_required_fields: tuple[str, ...]
    version_gaps: tuple[str, ...]
    out_of_order_input: bool
    as_of: str | None
    incomplete: bool
    notes: tuple[str, ...]


@dataclass(frozen=True)
class DebriefReport:
    """
    Strictly separates recorded historical facts from optional analytical commentary
    in compliance with MAP Principle 5 (No unprovable debrief conclusions).
    """

    recorded_timeline: list[dict[str, Any]]
    reconstructed_entities: dict[str, ReconstructedEntityState]
    causal_links: list[tuple[str, str]]
    evidence: ReconstructionEvidence
    analytical_commentary: list[str] = field(default_factory=list)
    external_causation_refs: list[tuple[str, str]] = field(default_factory=list)


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _detect_version_gaps(events: Sequence[dict[str, Any]]) -> list[str]:
    version_gaps: list[str] = []
    per_entity_versions: dict[str, list[int]] = {}
    for event in events:
        entity = event.get("entity") or {}
        entity_type = entity.get("type") or event.get("entity_type", "Unknown")
        entity_id = entity.get("id") or event.get("entity_id", "unknown")
        key = f"{entity_type}:{entity_id}"
        version = event.get("version")
        if isinstance(version, int):
            per_entity_versions.setdefault(key, []).append(version)

    for key, versions in per_entity_versions.items():
        if not versions:
            continue
        if versions[0] != 1:
            version_gaps.append(
                f"{key}: history begins at version {versions[0]} (expected version 1); earlier history may be missing"
            )
        expected = versions[0]
        for v in versions:
            if v != expected:
                version_gaps.append(f"{key}: expected version {expected}, saw {v}")
            expected = v + 1
    return version_gaps


def _normalize_and_validate(
    events: Sequence[dict[str, Any]],
) -> tuple[list[dict[str, Any]], ReconstructionEvidence]:
    missing: list[str] = []
    duplicates: list[str] = []
    seen: dict[str, dict[str, Any]] = {}
    input_order_ids: list[str] = []

    for idx, raw in enumerate(events):
        event = dict(raw)
        event_id = event.get("event_id")
        if not event_id:
            missing.append(f"index={idx}:event_id")
            continue
        for field_name in REQUIRED_EVENT_FIELDS:
            if field_name not in event:
                missing.append(f"{event_id}:{field_name}")
        if "occurred_at" not in event:
            continue
        input_order_ids.append(str(event_id))
        if event_id in seen:
            duplicates.append(str(event_id))
            continue
        # Skip events missing core reconstructability fields
        if any(f"{event_id}:{f}" in missing for f in ("occurred_at", "entity", "transition")):
            continue
        seen[str(event_id)] = event

    unique = list(seen.values())
    sorted_events = sorted(
        unique,
        key=lambda e: (_parse_timestamp(e["occurred_at"]), e["event_id"]),
    )
    sorted_ids = [e["event_id"] for e in sorted_events]
    first_seen_order: list[str] = []
    for eid in input_order_ids:
        if eid in seen and eid not in first_seen_order:
            first_seen_order.append(eid)
    out_of_order = first_seen_order != sorted_ids

    version_gaps = _detect_version_gaps(sorted_events)

    notes: list[str] = [
        "Timeline order is deterministic by (occurred_at, event_id); this is not guaranteed causal order.",
    ]
    if duplicates:
        notes.append("Duplicate event_id values were ignored after first occurrence.")
    if version_gaps:
        notes.append("Entity version gaps detected; history may be incomplete.")
    if missing:
        notes.append("Some events lacked required fields and were skipped or flagged.")
    if out_of_order:
        notes.append(
            "Input was not pre-sorted; reconstruction used deterministic (occurred_at, event_id) order."
        )

    incomplete = bool(missing or version_gaps or duplicates)
    evidence = ReconstructionEvidence(
        input_event_count=len(events),
        unique_event_count=len(sorted_events),
        duplicate_event_ids=tuple(duplicates),
        missing_required_fields=tuple(missing),
        version_gaps=tuple(version_gaps),
        out_of_order_input=out_of_order,
        as_of=None,
        incomplete=incomplete,
        notes=tuple(notes),
    )
    return sorted_events, evidence


def reconstruct_from_events(
    events: Sequence[dict[str, Any]],
    *,
    as_of: str | None = None,
) -> DebriefReport:
    """
    Pure, deterministic reconstruction from a sequence of events.

    - Deduplicates by event_id (first wins).
    - Orders by (occurred_at, event_id) regardless of input order.
    - Optionally stops applying transitions after `as_of` (inclusive).
    - Reports evidence coverage; never pretends a broken stream is complete.
    """
    ordered, evidence = _normalize_and_validate(events)
    if as_of is not None:
        as_of_dt = _parse_timestamp(as_of)
        ordered = [e for e in ordered if _parse_timestamp(e["occurred_at"]) <= as_of_dt]
        # Version gaps must reflect the as-of slice, not later events.
        version_gaps = _detect_version_gaps(ordered)
        notes = list(evidence.notes) + [f"Reconstructed as_of={as_of}."]
        if version_gaps and "Entity version gaps detected; history may be incomplete." not in notes:
            notes.append("Entity version gaps detected; history may be incomplete.")
        incomplete = bool(
            evidence.missing_required_fields or version_gaps or evidence.duplicate_event_ids
        )
        evidence = ReconstructionEvidence(
            input_event_count=evidence.input_event_count,
            unique_event_count=len(ordered),
            duplicate_event_ids=evidence.duplicate_event_ids,
            missing_required_fields=evidence.missing_required_fields,
            version_gaps=tuple(version_gaps),
            out_of_order_input=evidence.out_of_order_input,
            as_of=as_of,
            incomplete=incomplete,
            notes=tuple(notes),
        )

    reconstructed: dict[str, ReconstructedEntityState] = {}
    causal_links: list[tuple[str, str]] = []
    external_causation_refs: list[tuple[str, str]] = []
    seen_event_ids = {e["event_id"] for e in ordered}

    for event in ordered:
        event_id = event["event_id"]
        causation_id = event.get("causation_id")
        if causation_id:
            if causation_id in seen_event_ids:
                causal_links.append((causation_id, event_id))
            else:
                # Command or external cause not present in the operational event journal.
                external_causation_refs.append((str(causation_id), event_id))

        entity = event.get("entity") or {}
        entity_type = entity.get("type") or event.get("entity_type", "Unknown")
        entity_id = entity.get("id") or event.get("entity_id", "unknown")
        key = f"{entity_type}:{entity_id}"

        transition = event.get("transition") or {}
        to_state = (
            transition.get("to")
            or event.get("new_state")
            or event.get("to_state", "UNKNOWN")
        )
        producer = event.get("producer") or event.get("source_service") or event.get("service", "unknown")
        version = event.get("version") if isinstance(event.get("version"), int) else None

        prev = reconstructed.get(key)
        reconstructed[key] = ReconstructedEntityState(
            entity_type=entity_type,
            entity_id=entity_id,
            current_state=to_state,
            last_event_id=event_id,
            last_occurred_at=event["occurred_at"],
            owning_service=producer,
            transition_count=(prev.transition_count + 1) if prev else 1,
            last_version=version,
        )

    return DebriefReport(
        recorded_timeline=list(ordered),
        reconstructed_entities=reconstructed,
        causal_links=causal_links,
        evidence=evidence,
        analytical_commentary=[],
        external_causation_refs=external_causation_refs,
    )


def reconstruct_from_journal(
    journal: "SharedEventJournal",
    *,
    correlation_id: str | None = None,
    as_of: str | None = None,
) -> DebriefReport:
    """Consumes the cross-service SharedEventJournal to build a unified debrief."""
    ordered_events = journal.timeline(correlation_id=correlation_id)
    return reconstruct_from_events(ordered_events, as_of=as_of)
