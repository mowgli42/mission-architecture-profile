from __future__ import annotations

import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Callable

from fastapi import FastAPI, Request, Response

from services.common.outbox_dispatcher import EventSink, OutboxDispatcher
from services.common.schema_validation import build_event_schema_validator


CORRELATION_HEADER = "X-Correlation-ID"
_CORRELATION_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}")


def attach_correlation_echo(app: FastAPI) -> None:
    """Echo a well-formed X-Correlation-ID request header on the response (settlement P4 / D2).

    Malformed or missing values are ignored: no echo, no generation, no body change.
    """

    @app.middleware("http")
    async def correlation_echo(request: Request, call_next: Callable[[Request], Any]) -> Response:
        response: Response = await call_next(request)
        value = request.headers.get(CORRELATION_HEADER)
        if value is not None and _CORRELATION_RE.fullmatch(value):
            response.headers[CORRELATION_HEADER] = value
        return response


def attach_outbox_dispatcher(
    app: FastAPI,
    *,
    db_path: Path | str,
    sink: EventSink,
    service_name: str,
    poll_interval_seconds: float = 0.25,
    max_attempts: int = 5,
    enforce_schema: bool = True,
    validator: Callable[[dict[str, Any]], None] | None = None,
) -> OutboxDispatcher:
    resolved_validator = validator
    if resolved_validator is None and enforce_schema:
        resolved_validator = build_event_schema_validator()

    dispatcher = OutboxDispatcher(
        db_path=db_path,
        sink=sink,
        service_name=service_name,
        poll_interval_seconds=poll_interval_seconds,
        max_attempts=max_attempts,
        validator=resolved_validator,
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
    attach_correlation_echo(app)

    @app.get("/health/outbox", tags=["observability"])
    def outbox_health() -> dict[str, object]:
        pending = dispatcher.pending_count()
        dead_letter = dispatcher.dead_letter_count()
        return {
            "service": service_name,
            "pending_events": pending,
            "dead_letter_events": dead_letter,
            "freshness": "caught_up" if pending == 0 else "lagging",
            "status": "degraded" if dead_letter > 0 else "healthy",
        }

    return dispatcher
