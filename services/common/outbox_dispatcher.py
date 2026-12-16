from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol

from services.common.schema_validation import (
    EventSchemaValidationError,
    build_event_schema_validator,
)

logger = logging.getLogger("map.outbox_dispatcher")


class EventSink(Protocol):
    def publish(self, event: dict[str, Any]) -> None:
        ...


class InMemorySink:
    def __init__(self, *, deduplicate: bool = True) -> None:
        self.events: list[dict[str, Any]] = []
        self._seen_event_ids: set[str] = set()
        self.deduplicate = deduplicate

    def publish(self, event: dict[str, Any]) -> None:
        event_id = event["event_id"]
        if self.deduplicate and event_id in self._seen_event_ids:
            logger.info(
                "Duplicate event ignored at consumer sink",
                extra={
                    "event_id": event_id,
                    "correlation_id": event.get("correlation_id"),
                    "causation_id": event.get("causation_id"),
                },
            )
            return
        self._seen_event_ids.add(event_id)
        self.events.append(event)


class JsonlFileSink:
    def __init__(self, file_path: Path | str, *, deduplicate: bool = True) -> None:
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.deduplicate = deduplicate
        self._seen_event_ids: set[str] = self._load_existing_ids()

    def _load_existing_ids(self) -> set[str]:
        if not self.file_path.exists():
            return set()
        seen: set[str] = set()
        with self.file_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                if "event_id" in record:
                    seen.add(record["event_id"])
        return seen

    def publish(self, event: dict[str, Any]) -> None:
        event_id = event["event_id"]
        if self.deduplicate and event_id in self._seen_event_ids:
            return
        with self.file_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
            handle.flush()
        self._seen_event_ids.add(event_id)


@dataclass(frozen=True)
class OutboxRow:
    rowid: int
    event_id: str
    payload: dict[str, Any]
    status: str
    attempts: int


class OutboxDispatcher:
    def __init__(
        self,
        db_path: Path | str,
        sink: EventSink,
        *,
        service_name: str,
        batch_size: int = 50,
        poll_interval_seconds: float = 0.25,
        max_attempts: int = 5,
        validator: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        self.db_path = Path(db_path)
        self.sink = sink
        self.service_name = service_name
        self.batch_size = batch_size
        self.poll_interval_seconds = poll_interval_seconds
        self.max_attempts = max_attempts
        self.validator = validator
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def ensure_dispatch_columns(self) -> None:
        with self._connect() as conn:
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(outbox);").fetchall()}
            alterations = [
                ("status", "ALTER TABLE outbox ADD COLUMN status TEXT NOT NULL DEFAULT 'pending';"),
                ("published_at", "ALTER TABLE outbox ADD COLUMN published_at TEXT;"),
                ("attempts", "ALTER TABLE outbox ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;"),
                ("last_error", "ALTER TABLE outbox ADD COLUMN last_error TEXT;"),
                ("dead_lettered_at", "ALTER TABLE outbox ADD COLUMN dead_lettered_at TEXT;"),
            ]
            for column, ddl in alterations:
                if column in cols:
                    continue
                try:
                    conn.execute(ddl)
                except sqlite3.OperationalError as exc:
                    # Concurrent dispatchers may race on the same schema migration.
                    if "duplicate column" not in str(exc).lower():
                        raise

    def fetch_pending(self, conn: sqlite3.Connection) -> list[OutboxRow]:
        cursor = conn.execute(
            """
            SELECT rowid, event_id, payload, status, attempts
            FROM outbox
            WHERE status = 'pending'
            ORDER BY rowid ASC
            LIMIT ?
            """,
            (self.batch_size,),
        )
        rows: list[OutboxRow] = []
        for r in cursor.fetchall():
            payload = json.loads(r["payload"]) if isinstance(r["payload"], str) else r["payload"]
            rows.append(
                OutboxRow(
                    rowid=r["rowid"],
                    event_id=r["event_id"],
                    payload=payload,
                    status=r["status"],
                    attempts=r["attempts"],
                )
            )
        return rows

    def dispatch_once(self) -> int:
        self.ensure_dispatch_columns()
        published_count = 0

        with self._connect() as conn:
            pending_rows = self.fetch_pending(conn)

            for row in pending_rows:
                next_attempt = row.attempts + 1
                correlation_id = row.payload.get("correlation_id")
                causation_id = row.payload.get("causation_id")
                log_ctx = {
                    "service": self.service_name,
                    "event_id": row.event_id,
                    "correlation_id": correlation_id,
                    "causation_id": causation_id,
                    "attempt": next_attempt,
                    "max_attempts": self.max_attempts,
                }

                try:
                    if self.validator is not None:
                        self.validator(row.payload)

                    self.sink.publish(row.payload)

                    now_iso = datetime.now(timezone.utc).isoformat()
                    conn.execute(
                        """
                        UPDATE outbox
                        SET status = 'published',
                            published_at = ?,
                            attempts = ?,
                            last_error = NULL
                        WHERE rowid = ? AND status = 'pending'
                        """,
                        (now_iso, next_attempt, row.rowid),
                    )
                    published_count += 1
                    logger.info("Outbox event published", extra=log_ctx)

                except Exception as exc:
                    is_schema_error = isinstance(exc, EventSchemaValidationError)
                    exhausted = is_schema_error or (next_attempt >= self.max_attempts)
                    new_status = "dead_letter" if exhausted else "pending"
                    dead_lettered_at = datetime.now(timezone.utc).isoformat() if exhausted else None

                    conn.execute(
                        """
                        UPDATE outbox
                        SET status = ?,
                            attempts = ?,
                            last_error = ?,
                            dead_lettered_at = ?
                        WHERE rowid = ? AND status = 'pending'
                        """,
                        (new_status, next_attempt, str(exc), dead_lettered_at, row.rowid),
                    )

                    if exhausted:
                        logger.error("Outbox event moved to dead_letter", extra={**log_ctx, "error": str(exc)})
                    else:
                        logger.warning("Outbox publish failed; row remains pending for retry", extra={**log_ctx, "error": str(exc)})

        return published_count

    def pending_count(self) -> int:
        self.ensure_dispatch_columns()
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM outbox WHERE status = 'pending';").fetchone()
            return int(row["cnt"])

    def dead_letter_count(self) -> int:
        self.ensure_dispatch_columns()
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM outbox WHERE status = 'dead_letter';").fetchone()
            return int(row["cnt"])

    async def run_forever(self) -> None:
        logger.info("Starting outbox dispatcher loop", extra={"service": self.service_name, "db_path": str(self.db_path)})
        while not self._stop_event.is_set():
            await asyncio.to_thread(self.dispatch_once)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.poll_interval_seconds)
            except asyncio.TimeoutError:
                continue

    def start(self) -> asyncio.Task[None]:
        self._stop_event.clear()
        self._task = asyncio.create_task(self.run_forever(), name=f"outbox-dispatcher-{self.service_name}")
        return self._task

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
            self._task = None


def create_reference_dispatcher(
    db_path: Path | str,
    sink: EventSink,
    *,
    service_name: str,
    schema_path: Path | str | None = None,
    max_attempts: int = 5,
    poll_interval_seconds: float = 0.25,
) -> OutboxDispatcher:
    validator = build_event_schema_validator(schema_path) if schema_path is not None else build_event_schema_validator()
    return OutboxDispatcher(
        db_path=db_path,
        sink=sink,
        service_name=service_name,
        max_attempts=max_attempts,
        poll_interval_seconds=poll_interval_seconds,
        validator=validator,
    )
