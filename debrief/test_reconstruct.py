from __future__ import annotations

import uuid

from debrief.reconstruct import reconstruct_from_events


def _event(
    *,
    entity_id: str,
    from_state: str,
    to_state: str,
    occurred_at: str,
    event_id: str | None = None,
    version: int | None = None,
    causation_id: str | None = None,
) -> dict:
    payload = {
        "event_id": event_id or str(uuid.uuid4()),
        "event_type": "StateTransitioned",
        "schema_version": "1",
        "occurred_at": occurred_at,
        "producer": "test-service",
        "correlation_id": "corr-1",
        "actor": {"id": "actor-1", "kind": "system", "auth_method": "test"},
        "entity": {"type": "Task", "id": entity_id},
        "transition": {"from": from_state, "to": to_state, "reason": "test"},
    }
    if version is not None:
        payload["version"] = version
    if causation_id is not None:
        payload["causation_id"] = causation_id
    return payload


def test_reconstruction_is_order_independent_and_dedupes() -> None:
    e1 = _event(
        entity_id="t1",
        from_state="NONE",
        to_state="CREATED",
        occurred_at="2026-12-16T10:00:00+00:00",
        version=1,
    )
    e2 = _event(
        entity_id="t1",
        from_state="CREATED",
        to_state="ASSIGNED",
        occurred_at="2026-12-16T10:00:01+00:00",
        version=2,
        causation_id=e1["event_id"],
    )
    dup = dict(e1)

    shuffled = [e2, dup, e1]
    report = reconstruct_from_events(shuffled)

    assert report.reconstructed_entities["Task:t1"].current_state == "ASSIGNED"
    assert report.evidence.duplicate_event_ids == (e1["event_id"],)
    assert report.evidence.out_of_order_input is True
    assert report.recorded_timeline[0]["event_id"] == e1["event_id"]
    assert (e1["event_id"], e2["event_id"]) in report.causal_links


def test_as_of_stops_before_later_transitions() -> None:
    e1 = _event(
        entity_id="t1",
        from_state="NONE",
        to_state="CREATED",
        occurred_at="2026-12-16T10:00:00+00:00",
        version=1,
    )
    e2 = _event(
        entity_id="t1",
        from_state="CREATED",
        to_state="ASSIGNED",
        occurred_at="2026-12-16T10:00:05+00:00",
        version=2,
    )
    report = reconstruct_from_events([e1, e2], as_of="2026-12-16T10:00:02+00:00")
    assert report.reconstructed_entities["Task:t1"].current_state == "CREATED"
    assert report.evidence.as_of == "2026-12-16T10:00:02+00:00"


def test_version_gap_marks_incomplete() -> None:
    e1 = _event(
        entity_id="t1",
        from_state="NONE",
        to_state="CREATED",
        occurred_at="2026-12-16T10:00:00+00:00",
        version=1,
    )
    e3 = _event(
        entity_id="t1",
        from_state="CREATED",
        to_state="ASSIGNED",
        occurred_at="2026-12-16T10:00:02+00:00",
        version=3,
    )
    report = reconstruct_from_events([e1, e3])
    assert report.evidence.incomplete is True
    assert report.evidence.version_gaps


def test_missing_initial_versions_marked_incomplete() -> None:
    e3 = _event(
        entity_id="t1",
        from_state="CREATED",
        to_state="ASSIGNED",
        occurred_at="2026-12-16T10:00:02+00:00",
        version=3,
    )
    report = reconstruct_from_events([e3])
    assert report.evidence.incomplete is True
    assert any("begins at version 3" in gap for gap in report.evidence.version_gaps)


def test_as_of_recomputes_version_gaps_on_slice() -> None:
    e1 = _event(
        entity_id="t1",
        from_state="NONE",
        to_state="CREATED",
        occurred_at="2026-12-16T10:00:00+00:00",
        version=1,
    )
    e2 = _event(
        entity_id="t1",
        from_state="CREATED",
        to_state="ASSIGNED",
        occurred_at="2026-12-16T10:00:05+00:00",
        version=2,
    )
    e4 = _event(
        entity_id="t1",
        from_state="ASSIGNED",
        to_state="ACCEPTED",
        occurred_at="2026-12-16T10:00:10+00:00",
        version=4,
    )
    full = reconstruct_from_events([e1, e2, e4])
    assert full.evidence.version_gaps

    as_of = reconstruct_from_events([e1, e2, e4], as_of="2026-12-16T10:00:06+00:00")
    assert as_of.reconstructed_entities["Task:t1"].current_state == "ASSIGNED"
    assert as_of.evidence.version_gaps == ()


def test_external_causation_separated_from_event_links() -> None:
    cmd_id = str(uuid.uuid4())
    e1 = _event(
        entity_id="t1",
        from_state="NONE",
        to_state="CREATED",
        occurred_at="2026-12-16T10:00:00+00:00",
        version=1,
        causation_id=cmd_id,
    )
    e2 = _event(
        entity_id="t1",
        from_state="CREATED",
        to_state="ASSIGNED",
        occurred_at="2026-12-16T10:00:01+00:00",
        version=2,
        causation_id=e1["event_id"],
    )
    report = reconstruct_from_events([e1, e2])
    assert (e1["event_id"], e2["event_id"]) in report.causal_links
    assert (cmd_id, e1["event_id"]) in report.external_causation_refs
    assert any("not guaranteed causal order" in n for n in report.evidence.notes)
