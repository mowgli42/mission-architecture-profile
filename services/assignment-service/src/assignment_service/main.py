from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from services.common.fastapi_integration import attach_outbox_dispatcher
from services.common.identity import VerifiedActorContext
from services.common.outbox_dispatcher import EventSink, JsonlFileSink
from services.common.policy import ServicePolicy, load_service_policy, require_authorized_actor
from services.common.state_machine import InvalidTransitionError, assert_allowed_transition
from .domain.state_machine import INITIAL_STATE, TRANSITIONS

SERVICE_NAME = "assignment-service"


class CreateAssignmentRequest(BaseModel):
    assignment_id: str = Field(..., min_length=1)
    task_id: str = Field(..., min_length=1)
    asset_id: str = Field(..., min_length=1)
    correlation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    causation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class TransitionAssignmentRequest(BaseModel):
    to_state: str = Field(..., min_length=1)
    expected_version: int = Field(..., ge=1)
    reason: str = Field(default="transition_requested", min_length=1)
    correlation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    causation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS assignments (
                assignment_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                asset_id TEXT NOT NULL,
                status TEXT NOT NULL,
                version INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS outbox (
                event_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                published_at TEXT,
                last_error TEXT,
                dead_lettered_at TEXT
            );
            """
        )


def _build_event(
    *,
    event_id: str,
    occurred_at: str,
    actor: VerifiedActorContext,
    assignment_id: str,
    from_state: str,
    to_state: str,
    reason: str,
    version: int,
    correlation_id: str,
    causation_id: str,
) -> dict[str, Any]:
    return {
        "event_id": event_id,
        "event_type": "StateTransitioned",
        "schema_version": "1",
        "occurred_at": occurred_at,
        "producer": SERVICE_NAME,
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "actor": actor.to_event_actor(),
        "entity": {"type": "Assignment", "id": assignment_id},
        "transition": {"from": from_state, "to": to_state, "reason": reason},
        "version": version,
    }


def create_app(
    *,
    db_path: Path | str | None = None,
    sink: EventSink | None = None,
    policy: ServicePolicy | None = None,
    enforce_schema: bool = True,
) -> FastAPI:
    resolved_db = Path(db_path or os.getenv("ASSIGNMENT_SERVICE_DB", "var/db/assignment-service.db"))
    resolved_sink = sink or JsonlFileSink(
        os.getenv("ASSIGNMENT_SERVICE_SINK", "var/sinks/assignment-service.jsonl")
    )
    resolved_policy = policy or load_service_policy(SERVICE_NAME)

    init_db(resolved_db)

    app = FastAPI(title="MAP Assignment Service")
    attach_outbox_dispatcher(
        app,
        db_path=resolved_db,
        sink=resolved_sink,
        service_name=SERVICE_NAME,
        enforce_schema=enforce_schema,
    )

    @app.get("/assignments/{assignment_id}")
    def get_assignment(assignment_id: str) -> dict[str, Any]:
        with sqlite3.connect(resolved_db) as conn:
            row = conn.execute(
                """
                SELECT assignment_id, task_id, asset_id, status, version, updated_at
                FROM assignments WHERE assignment_id = ?;
                """,
                (assignment_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assignment '{assignment_id}' not found",
            )
        return {
            "assignment_id": row[0],
            "task_id": row[1],
            "asset_id": row[2],
            "status": row[3],
            "version": row[4],
            "updated_at": row[5],
        }

    @app.get("/assignments")
    def list_assignments_for_asset(asset_id: str | None = None) -> dict[str, Any]:
        with sqlite3.connect(resolved_db) as conn:
            if asset_id:
                rows = conn.execute(
                    """
                    SELECT assignment_id, task_id, asset_id, status, version, updated_at
                    FROM assignments WHERE asset_id = ?;
                    """,
                    (asset_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT assignment_id, task_id, asset_id, status, version, updated_at
                    FROM assignments;
                    """
                ).fetchall()
        return {
            "assignments": [
                {
                    "assignment_id": r[0],
                    "task_id": r[1],
                    "asset_id": r[2],
                    "status": r[3],
                    "version": r[4],
                    "updated_at": r[5],
                }
                for r in rows
            ]
        }

    @app.post("/assignments", status_code=status.HTTP_201_CREATED)
    def create_assignment(
        cmd: CreateAssignmentRequest,
        actor: VerifiedActorContext = Depends(require_authorized_actor(resolved_policy, "*")),
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        event_id = str(uuid.uuid4())
        version = 1
        event_payload = _build_event(
            event_id=event_id,
            occurred_at=now_iso,
            actor=actor,
            assignment_id=cmd.assignment_id,
            from_state="NONE",
            to_state=INITIAL_STATE,
            reason=f"requested_asset_{cmd.asset_id}_for_task_{cmd.task_id}",
            version=version,
            correlation_id=cmd.correlation_id,
            causation_id=cmd.causation_id,
        )

        try:
            with sqlite3.connect(resolved_db) as conn:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO assignments
                            (assignment_id, task_id, asset_id, status, version, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?);
                        """,
                        (cmd.assignment_id, cmd.task_id, cmd.asset_id, INITIAL_STATE, version, now_iso),
                    )
                    conn.execute(
                        "INSERT INTO outbox (event_id, payload, status) VALUES (?, ?, 'pending');",
                        (event_id, json.dumps(event_payload, sort_keys=True)),
                    )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Assignment '{cmd.assignment_id}' already exists",
            ) from exc

        return {
            "assignment_id": cmd.assignment_id,
            "status": INITIAL_STATE,
            "version": version,
            "event_id": event_id,
            "actor": actor.to_event_actor(),
        }

    @app.post("/assignments/{assignment_id}/transitions", status_code=status.HTTP_200_OK)
    def transition_assignment(
        assignment_id: str,
        cmd: TransitionAssignmentRequest,
        actor: VerifiedActorContext = Depends(require_authorized_actor(resolved_policy, "*")),
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        event_id = str(uuid.uuid4())

        with sqlite3.connect(resolved_db) as conn:
            conn.row_factory = sqlite3.Row
            with conn:
                row = conn.execute(
                    "SELECT status, version FROM assignments WHERE assignment_id = ?;",
                    (assignment_id,),
                ).fetchone()
                if row is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Assignment '{assignment_id}' not found",
                    )

                current_state = str(row["status"])
                current_version = int(row["version"])
                if current_version != cmd.expected_version:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            f"Version conflict for assignment '{assignment_id}': "
                            f"expected {cmd.expected_version}, actual {current_version}"
                        ),
                    )

                try:
                    assert_allowed_transition(
                        TRANSITIONS,
                        current_state=current_state,
                        target_state=cmd.to_state,
                    )
                except InvalidTransitionError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=str(exc),
                    ) from exc

                next_version = current_version + 1
                event_payload = _build_event(
                    event_id=event_id,
                    occurred_at=now_iso,
                    actor=actor,
                    assignment_id=assignment_id,
                    from_state=current_state,
                    to_state=cmd.to_state,
                    reason=cmd.reason,
                    version=next_version,
                    correlation_id=cmd.correlation_id,
                    causation_id=cmd.causation_id,
                )
                conn.execute(
                    "UPDATE assignments SET status = ?, version = ?, updated_at = ? WHERE assignment_id = ?;",
                    (cmd.to_state, next_version, now_iso, assignment_id),
                )
                conn.execute(
                    "INSERT INTO outbox (event_id, payload, status) VALUES (?, ?, 'pending');",
                    (event_id, json.dumps(event_payload, sort_keys=True)),
                )

        return {
            "assignment_id": assignment_id,
            "status": cmd.to_state,
            "version": next_version,
            "event_id": event_id,
            "actor": actor.to_event_actor(),
        }

    return app


app = create_app()
