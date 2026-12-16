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

SERVICE_NAME = "assignment-service"


class CreateAssignmentRequest(BaseModel):
    assignment_id: str = Field(..., min_length=1)
    task_id: str = Field(..., min_length=1)
    asset_id: str = Field(..., min_length=1)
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
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS outbox (
                event_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
            );
            """
        )


def create_app(
    *,
    db_path: Path | str | None = None,
    sink: EventSink | None = None,
    policy: ServicePolicy | None = None,
    enforce_schema: bool = False,
) -> FastAPI:
    resolved_db = Path(db_path or os.getenv("ASSIGNMENT_SERVICE_DB", "var/db/assignment-service.db"))
    resolved_sink = sink or JsonlFileSink(os.getenv("ASSIGNMENT_SERVICE_SINK", "var/sinks/assignment-service.jsonl"))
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

    @app.post("/assignments", status_code=status.HTTP_201_CREATED)
    def create_assignment(
        cmd: CreateAssignmentRequest,
        actor: VerifiedActorContext = Depends(require_authorized_actor(resolved_policy, "*")),
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        event_id = str(uuid.uuid4())
        event_payload = {
            "event_id": event_id,
            "event_type": "StateTransitioned",
            "schema_version": "1",
            "occurred_at": now_iso,
            "producer": SERVICE_NAME,
            "correlation_id": cmd.correlation_id,
            "causation_id": cmd.causation_id,
            "actor": actor.to_event_actor(),
            "entity": {"type": "Assignment", "id": cmd.assignment_id},
            "transition": {
                "from": "NONE",
                "to": "ASSIGNED",
                "reason": f"assigned_asset_{cmd.asset_id}_to_task_{cmd.task_id}",
            },
        }

        try:
            with sqlite3.connect(resolved_db) as conn:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO assignments (assignment_id, task_id, asset_id, status, updated_at)
                        VALUES (?, ?, ?, 'ASSIGNED', ?);
                        """,
                        (cmd.assignment_id, cmd.task_id, cmd.asset_id, now_iso),
                    )
                    conn.execute(
                        "INSERT INTO outbox (event_id, payload, status) VALUES (?, ?, 'pending');",
                        (event_id, json.dumps(event_payload, sort_keys=True)),
                    )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Assignment '{cmd.assignment_id}' already exists") from exc

        return {"assignment_id": cmd.assignment_id, "status": "ASSIGNED", "event_id": event_id, "actor": actor.to_event_actor()}

    return app


app = create_app()
