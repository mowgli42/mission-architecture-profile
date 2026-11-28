from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import jsonschema

DEFAULT_EVENT_SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "schemas"
    / "events"
    / "state-transition-event.schema.json"
)


class EventSchemaValidationError(ValueError):
    """Raised when an outbox payload violates the normative MAP event JSON Schema."""


def build_event_schema_validator(
    schema_path: Path | str = DEFAULT_EVENT_SCHEMA_PATH,
) -> Callable[[dict[str, Any]], None]:
    """
    Loads schemas/events/state-transition-event.schema.json and returns a validator
    callable compatible with OutboxDispatcher(validator=...).
    """
    path = Path(schema_path)
    with path.open("r", encoding="utf-8") as handle:
        schema = json.load(handle)

    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)
    validator = validator_cls(schema)

    def _validate(event: dict[str, Any]) -> None:
        errors = sorted(validator.iter_errors(event), key=lambda e: list(e.path))
        if errors:
            details = "; ".join(
                f"{'.'.join(str(p) for p in err.path) or '<root>'}: {err.message}"
                for err in errors
            )
            raise EventSchemaValidationError(
                f"Event failed schema validation ({path.name}): {details}"
            )

    return _validate
