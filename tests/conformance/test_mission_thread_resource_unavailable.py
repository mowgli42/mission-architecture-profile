"""
Level-3 style mission-thread demonstration using real service APIs.

Platform becomes UNAVAILABLE → assignment evaluates → task cancelled → journal reconstructs.
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from assignment_service.main import create_app as create_assignment_app
from debrief.journal import SharedEventJournal
from debrief.reconstruct import reconstruct_from_journal
from platform_service.main import create_app as create_platform_app
from services.common.outbox_dispatcher import JsonlFileSink, OutboxDispatcher
from services.common.policy import ServicePolicy
from services.common.schema_validation import build_event_schema_validator
from task_service.main import create_app as create_task_app

ACTOR_HEADERS = {
    "X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway",
    "X-Verified-Actor-Kind": "service_account",
}


def _policy(name: str) -> ServicePolicy:
    return ServicePolicy.from_yaml_file(
        Path(__file__).resolve().parents[2] / "policies" / f"{name}.yaml"
    )


def _drain(db_path: Path, sink_path: Path, service_name: str) -> None:
    OutboxDispatcher(
        db_path,
        JsonlFileSink(sink_path),
        service_name=service_name,
        validator=build_event_schema_validator(),
    ).dispatch_once()


def test_platform_unavailable_propagates_through_real_service_apis(tmp_path: Path) -> None:
    corr = str(uuid.uuid4())
    root_cmd = str(uuid.uuid4())

    task_db = tmp_path / "task.db"
    assignment_db = tmp_path / "assignment.db"
    platform_db = tmp_path / "platform.db"
    task_sink = tmp_path / "sinks" / "task.jsonl"
    assignment_sink = tmp_path / "sinks" / "assignment.jsonl"
    platform_sink = tmp_path / "sinks" / "platform.jsonl"

    task_app = create_task_app(
        db_path=task_db, sink=JsonlFileSink(task_sink), policy=_policy("task-service")
    )
    assignment_app = create_assignment_app(
        db_path=assignment_db,
        sink=JsonlFileSink(assignment_sink),
        policy=_policy("assignment-service"),
    )
    platform_app = create_platform_app(
        db_path=platform_db,
        sink=JsonlFileSink(platform_sink),
        policy=_policy("platform-service"),
    )

    with TestClient(task_app) as task_client, TestClient(assignment_app) as assignment_client, TestClient(
        platform_app
    ) as platform_client:
        plat = platform_client.post(
            "/platforms",
            json={"platform_id": "uav-7", "correlation_id": corr, "causation_id": root_cmd},
            headers=ACTOR_HEADERS,
        )
        assert plat.status_code == 201, plat.text
        assert plat.json()["status"] == "AVAILABLE"

        task = task_client.post(
            "/tasks",
            json={
                "task_id": "task-42",
                "title": "ISR lane",
                "correlation_id": corr,
                "causation_id": root_cmd,
            },
            headers=ACTOR_HEADERS,
        )
        assert task.status_code == 201, task.text
        assert task.json()["status"] == "PLANNED"

        asg = assignment_client.post(
            "/assignments",
            json={
                "assignment_id": "asg-9",
                "task_id": "task-42",
                "asset_id": "uav-7",
                "correlation_id": corr,
                "causation_id": task.json()["event_id"],
            },
            headers=ACTOR_HEADERS,
        )
        assert asg.status_code == 201, asg.text
        assert asg.json()["status"] == "REQUESTED"

        asg_assigned = assignment_client.post(
            "/assignments/asg-9/transitions",
            json={
                "to_state": "ASSIGNED",
                "expected_version": 1,
                "reason": "resource_committed",
                "correlation_id": corr,
                "causation_id": asg.json()["event_id"],
            },
            headers=ACTOR_HEADERS,
        )
        assert asg_assigned.status_code == 200, asg_assigned.text

        task_assigned = task_client.post(
            "/tasks/task-42/transitions",
            json={
                "to_state": "ASSIGNED",
                "expected_version": 1,
                "reason": "assignment_active",
                "correlation_id": corr,
                "causation_id": asg_assigned.json()["event_id"],
            },
            headers=ACTOR_HEADERS,
        )
        assert task_assigned.status_code == 200, task_assigned.text

        plat_assigned = platform_client.post(
            "/platforms/uav-7/transitions",
            json={
                "to_state": "ASSIGNED",
                "expected_version": 1,
                "reason": "committed_to_task",
                "correlation_id": corr,
                "causation_id": asg_assigned.json()["event_id"],
            },
            headers=ACTOR_HEADERS,
        )
        assert plat_assigned.status_code == 200, plat_assigned.text

        plat_down = platform_client.post(
            "/platforms/uav-7/transitions",
            json={
                "to_state": "UNAVAILABLE",
                "expected_version": 2,
                "reason": "link_lost",
                "correlation_id": corr,
                "causation_id": plat_assigned.json()["event_id"],
            },
            headers=ACTOR_HEADERS,
        )
        assert plat_down.status_code == 200, plat_down.text
        platform_event_id = plat_down.json()["event_id"]

        listed = assignment_client.get("/assignments", params={"asset_id": "uav-7"})
        assert listed.status_code == 200
        affected = listed.json()["assignments"]
        assert len(affected) == 1
        assert affected[0]["status"] == "ASSIGNED"

        cancelled = assignment_client.post(
            f"/assignments/{affected[0]['assignment_id']}/transitions",
            json={
                "to_state": "CANCELLED",
                "expected_version": affected[0]["version"],
                "reason": "platform_unavailable",
                "correlation_id": corr,
                "causation_id": platform_event_id,
            },
            headers=ACTOR_HEADERS,
        )
        assert cancelled.status_code == 200, cancelled.text
        cancelled_event_id = cancelled.json()["event_id"]

        task_eval = task_client.post(
            "/tasks/task-42/transitions",
            json={
                "to_state": "CANCELLED",
                "expected_version": 2,
                "reason": "assignment_cancelled_platform_unavailable",
                "correlation_id": corr,
                "causation_id": cancelled_event_id,
            },
            headers=ACTOR_HEADERS,
        )
        assert task_eval.status_code == 200, task_eval.text

        assert platform_client.get("/platforms/uav-7").json()["status"] == "UNAVAILABLE"
        assert assignment_client.get("/assignments/asg-9").json()["status"] == "CANCELLED"
        assert task_client.get("/tasks/task-42").json()["status"] == "CANCELLED"

    time.sleep(0.35)
    _drain(task_db, task_sink, "task-service")
    _drain(assignment_db, assignment_sink, "assignment-service")
    _drain(platform_db, platform_sink, "platform-service")

    journal = SharedEventJournal(tmp_path / "journal" / "mission.jsonl")
    merge = journal.merge_sinks([task_sink, assignment_sink, platform_sink])
    assert merge.events_ingested >= 8

    debrief = reconstruct_from_journal(journal, correlation_id=corr)
    assert debrief.reconstructed_entities["Platform:uav-7"].current_state == "UNAVAILABLE"
    assert debrief.reconstructed_entities["Assignment:asg-9"].current_state == "CANCELLED"
    assert debrief.reconstructed_entities["Task:task-42"].current_state == "CANCELLED"
    assert debrief.analytical_commentary == []
    assert (platform_event_id, cancelled_event_id) in debrief.causal_links
    assert any(ref[0] == root_cmd for ref in debrief.external_causation_refs)
