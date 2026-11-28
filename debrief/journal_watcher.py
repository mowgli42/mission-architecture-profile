from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from debrief.journal import SharedEventJournal


@dataclass(frozen=True)
class WatcherFreshness:
    caught_up: bool
    tracked_files: int
    lagging_files: int
    unread_bytes: int
    last_ingested_at: str | None


class JournalWatcher:
    """Restart-safe tailer for one or more JSONL sink files into a SharedEventJournal."""

    def __init__(
        self,
        journal: SharedEventJournal,
        sink_paths: Sequence[Path | str],
        *,
        offset_state_path: Path | str | None = None,
        poll_interval_seconds: float = 0.1,
    ) -> None:
        self.journal = journal
        self.sink_paths = [Path(p) for p in sink_paths]
        self.poll_interval_seconds = poll_interval_seconds

        if offset_state_path is not None:
            self.offset_state_path = Path(offset_state_path)
        elif journal.journal_path is not None:
            self.offset_state_path = journal.journal_path.with_suffix(".offsets.json")
        else:
            self.offset_state_path = None

        self._offsets: dict[str, int] = self._load_offsets()
        self.last_ingested_at: str | None = None
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def _load_offsets(self) -> dict[str, int]:
        if self.offset_state_path is None or not self.offset_state_path.exists():
            return {}
        raw = json.loads(self.offset_state_path.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in raw.items()}

    def _save_offsets(self) -> None:
        if self.offset_state_path is None:
            return
        self.offset_state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.offset_state_path.with_suffix(".offsets.tmp")
        tmp_path.write_text(json.dumps(self._offsets, indent=2, sort_keys=True), encoding="utf-8")
        tmp_path.replace(self.offset_state_path)

    def poll_once(self) -> int:
        total_ingested = 0
        offsets_changed = False

        for sink_path in self.sink_paths:
            if not sink_path.exists():
                continue

            key = str(sink_path.resolve())
            file_size = sink_path.stat().st_size
            offset = self._offsets.get(key, 0)

            if file_size < offset:
                offset = 0
                offsets_changed = True

            if file_size == offset:
                continue

            new_events: list[dict[str, Any]] = []
            with sink_path.open("rb") as handle:
                handle.seek(offset)
                while True:
                    line_bytes = handle.readline()
                    if not line_bytes:
                        break
                    if not line_bytes.endswith(b"\n"):
                        break
                    offset = handle.tell()
                    stripped = line_bytes.strip()
                    if not stripped:
                        continue
                    new_events.append(json.loads(stripped.decode("utf-8")))

            if new_events:
                ingested, _ = self.journal.ingest_events(new_events, persist=True)
                total_ingested += ingested

            if self._offsets.get(key, 0) != offset:
                self._offsets[key] = offset
                offsets_changed = True

        if offsets_changed:
            self._save_offsets()
        if total_ingested > 0:
            self.last_ingested_at = datetime.now(timezone.utc).isoformat()

        return total_ingested

    def freshness(self) -> WatcherFreshness:
        lagging_files = 0
        unread_bytes = 0

        for sink_path in self.sink_paths:
            if not sink_path.exists():
                continue
            key = str(sink_path.resolve())
            size = sink_path.stat().st_size
            offset = self._offsets.get(key, 0)
            if size > offset:
                lagging_files += 1
                unread_bytes += size - offset

        return WatcherFreshness(
            caught_up=(lagging_files == 0),
            tracked_files=len(self.sink_paths),
            lagging_files=lagging_files,
            unread_bytes=unread_bytes,
            last_ingested_at=self.last_ingested_at,
        )

    async def run_forever(self) -> None:
        while not self._stop_event.is_set():
            await asyncio.to_thread(self.poll_once)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.poll_interval_seconds)
            except asyncio.TimeoutError:
                continue

    def start(self) -> asyncio.Task[None]:
        self._stop_event.clear()
        self._task = asyncio.create_task(self.run_forever(), name="map-shared-journal-watcher")
        return self._task

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
            self._task = None
