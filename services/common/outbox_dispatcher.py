from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol

logger = logging.getLogger("map.outbox_dispatcher")


class EventSink(Protocol):
    """Target transport sink for published state-transition events."""

    def publish(self, event: dict[str, Any]) -> None:
        """Hand off a single event payload. Raise an exception on delivery failure."""
        ...


class InMemorySink:
    """In-memory sink for deterministic unit/recovery tests and consumer-side dedup."""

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
    """Append-only JSONL sink simulating an external event journal without infrastructure."""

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
    """
    At-least-once outbox publisher for SQLite-backed MAP services.

    Guarantees:
    - Authoritative state + outbox rows remain the sole source of truth.
    - Rows are marked 'published' ONLY after sink.publish() succeeds.
    - Process restarts automatically resume all rows still in 'pending' status.
    """

    def __init__(
        self,
        db_path: Path | str,
        sink: EventSink,
        *,
        service_name: str,
        batch_size: int = 50,
        poll_interval_seconds: float = 0.25,
        validator: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.sink = sink
        self.service_name = service_name
        self.batch_size = batch_size
        self.poll_interval_seconds = poll_interval_seconds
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
        """
        Ensures operational tracking columns exist on the existing outbox table
        without altering authoritative domain state.
        """
        with self._connect() as conn:
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(outbox);").fetchall()
            }
            if "status" not in cols:
                conn.execute(
                    "ALTER TABLE outbox ADD COLUMN status TEXT NOT NULL DEFAULT 'pending';"
                )
            if "published_at" not in cols:
                conn.execute("ALTER TABLE outbox ADD COLUMN published_at TEXT;")
            if "attempts" not in cols:
                conn.execute(
                    "ALTER TABLE outbox ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;"
                )
            if "last_error" not in cols:
                conn.execute("ALTER TABLE outbox ADD COLUMN last_error TEXT;")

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
            payload = (
                json.loads(r["payload"])
                if isinstance(r["payload"], str)
                else r["payload"]
            )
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
        """
        Polls and publishes one batch of pending outbox events synchronously.
        Returns the count of events successfully published in this pass.
        """
        self.ensure_dispatch_columns()
        published_count = 0

        with self._connect() as conn:
            pending_rows = self.fetch_pending(conn)

            for row in pending_rows:
                correlation_id = row.payload.get("correlation_id")
                causation_id = row.payload.get("causation_id")
                log_ctx = {
                    "service": self.service_name,
                    "event_id": row.event_id,
                    "correlation_id": correlation_id,
                    "causation_id": causation_id,
                    "attempt": row.attempts + 1,
                }

                try:
                    if self.validator is not None:
                        self.validator(row.payload)

                    # Hand off to sink BEFORE mutating outbox status (at-least-once)
                    self.sink.publish(row.payload)

                    now_iso = datetime.now(timezone.utc).isoformat()
                    conn.execute(
                        """
                        UPDATE outbox
                        SET status = 'published',
                            published_at = ?,
                            attempts = attempts + 1,
                            last_error = NULL
                        WHERE rowid = ? AND status = 'pending'
                        """,
                        (now_iso, row.rowid),
                    )
                    published_count += 1
                    logger.info("Outbox event published", extra=log_ctx)

                except Exception as exc:
                    # Leave status = 'pending' so subsequent runs or restarts retry
                    conn.execute(
                        """
                        UPDATE outbox
                        SET attempts = attempts + 1,
                            last_error = ?
                        WHERE rowid = ? AND status = 'pending'
                        """,
                        (str(exc), row.rowid),
                    )
                    logger.warning(
                        "Outbox publish failed; row remains pending for retry",
                        extra={**log_ctx, "error": str(exc)},
                    )

        return published_count

    def pending_count(self) -> int:
        """Observability helper for operators and AI agents inspecting backlog depth."""
        self.ensure_dispatch_columns()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM outbox WHERE status = 'pending';"
            ).fetchone()
            return int(row["cnt"])

    async def run_forever(self) -> None:
        """Async polling loop suitable for FastAPI lifespan background execution."""
        logger.info(
            "Starting outbox dispatcher loop",
            extra={"service": self.service_name, "db_path": str(self.db_path)},
        )
        # Immediate recovery drain on startup before entering sleep interval
        while not self._stop_event.is_set():
            await asyncio.to_thread(self.dispatch_once)
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self.poll_interval_seconds
                )
            except asyncio.TimeoutError:
                continue

    def start(self) -> asyncio.Task[None]:
        self._stop_event.clear()
        self._task = asyncio.create_task(
            self.run_forever(), name=f"outbox-dispatcher-{self.service_name}"
        )
        return self._task

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
            self._task = None
