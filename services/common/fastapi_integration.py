from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI

from services.common.outbox_dispatcher import EventSink, OutboxDispatcher


def attach_outbox_dispatcher(
    app: FastAPI,
    *,
    db_path: Path | str,
    sink: EventSink,
    service_name: str,
    poll_interval_seconds: float = 0.25,
) -> OutboxDispatcher:
    """
    Wires OutboxDispatcher into a FastAPI service lifecycle and exposes
    a read-only /health/outbox observability endpoint without touching domain logic.
    """
    dispatcher = OutboxDispatcher(
        db_path=db_path,
        sink=sink,
        service_name=service_name,
        poll_interval_seconds=poll_interval_seconds,
    )

    existing_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(target_app: FastAPI) -> AsyncIterator[None]:
        dispatcher.start()
        try:
            async with existing_lifespan(target_app) as state:
                yield state
        finally:
            await dispatcher.stop()

    app.router.lifespan_context = lifespan

    @app.get("/health/outbox", tags=["observability"])
    def outbox_health() -> dict[str, object]:
        pending = dispatcher.pending_count()
        return {
            "service": service_name,
            "pending_events": pending,
            "freshness": "caught_up" if pending == 0 else "lagging",
        }

    return dispatcher
