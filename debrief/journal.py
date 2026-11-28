from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Sequence


def _parse_timestamp(value: str) -> datetime:
    """Normalizes ISO-8601 timestamps (including 'Z') for deterministic sorting."""
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


@dataclass(frozen=True)
class JournalIngestionReport:
    """Factual summary of a read-side journal merge."""

    sources_read: int
    records_scanned: int
    events_ingested: int
    duplicates_skipped: int


class SharedEventJournal:
    """
    Read-side append-only event journal that merges outbox streams from multiple
    MAP services into a single deduplicated, causally ordered timeline.

    Invariants:
    - Authoritative state remains inside each service (Principle 1).
    - Deduplicates strictly by `event_id` (at-least-once consumer guarantee).
    - Preserves recorded facts verbatim without mutating payloads (Principle 5).
    """

    def __init__(self, journal_path: Path | str | None = None) -> None:
        self.journal_path = Path(journal_path) if journal_path is not None else None
        self._events_by_id: dict[str, dict[str, Any]] = {}
        if self.journal_path is not None and self.journal_path.exists():
            self.ingest_jsonl(self.journal_path, persist=False)

    def ingest_events(
        self,
        events: Iterable[dict[str, Any]],
        *,
        persist: bool = True,
    ) -> tuple[int, int]:
        """Ingests in-memory event dictionaries. Returns (ingested_count, duplicate_count)."""
        ingested = 0
        duplicates = 0
        newly_added: list[dict[str, Any]] = []

        for event in events:
            event_id = event.get("event_id")
            if not event_id:
                raise ValueError("Event missing required 'event_id'")
            if event_id in self._events_by_id:
                duplicates += 1
                continue
            self._events_by_id[event_id] = dict(event)
            newly_added.append(event)
            ingested += 1

        if persist and self.journal_path is not None and newly_added:
            self.journal_path.parent.mkdir(parents=True, exist_ok=True)
            with self.journal_path.open("a", encoding="utf-8") as handle:
                for event in newly_added:
                    handle.write(json.dumps(event, sort_keys=True) + "\n")
                handle.flush()

        return ingested, duplicates

    def ingest_jsonl(
        self,
        sink_path: Path | str,
        *,
        persist: bool = True,
    ) -> tuple[int, int]:
        """Reads a single service's JSONL outbox sink file into the shared journal."""
        path = Path(sink_path)
        if not path.exists():
            return 0, 0

        parsed: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as handle:
            for line_num, raw_line in enumerate(handle, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    parsed.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Corrupt JSONL record in {path} at line {line_num}"
                    ) from exc

        return self.ingest_events(parsed, persist=persist)

    def merge_sinks(
        self,
        sink_paths: Sequence[Path | str],
    ) -> JournalIngestionReport:
        """Merges multiple service outbox sink files into the shared journal."""
        total_ingested = 0
        total_duplicates = 0
        sources_read = 0

        for sink_path in sink_paths:
            path = Path(sink_path)
            if not path.exists():
                continue
            sources_read += 1
            ingested, duplicates = self.ingest_jsonl(path, persist=True)
            total_ingested += ingested
            total_duplicates += duplicates

        return JournalIngestionReport(
            sources_read=sources_read,
            records_scanned=total_ingested + total_duplicates,
            events_ingested=total_ingested,
            duplicates_skipped=total_duplicates,
        )

    def timeline(
        self,
        *,
        correlation_id: str | None = None,
        entity_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Returns events sorted deterministically by (occurred_at, event_id),
        optionally filtered by correlation_id or entity_id.
        """
        candidates = list(self._events_by_id.values())
        if correlation_id is not None:
            candidates = [
                e for e in candidates if e.get("correlation_id") == correlation_id
            ]
        if entity_id is not None:
            candidates = [
                e
                for e in candidates
                if (e.get("entity") or {}).get("id") == entity_id
                or e.get("entity_id") == entity_id
            ]

        return sorted(
            candidates,
            key=lambda e: (_parse_timestamp(e["occurred_at"]), e["event_id"]),
        )
