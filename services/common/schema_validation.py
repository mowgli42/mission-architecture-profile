from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import jsonschema
from referencing import Registry, Resource

SCHEMAS_ROOT = Path(__file__).resolve().parents[2] / "schemas"
DEFAULT_EVENT_SCHEMA_PATH = SCHEMAS_ROOT / "events" / "state-transition-event.schema.json"
DEFAULT_ACTOR_SCHEMA_PATH = SCHEMAS_ROOT / "common" / "actor-context.schema.json"


class EventSchemaValidationError(ValueError):
    """Raised when an outbox payload violates the normative MAP event JSON Schema."""


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def build_event_schema_validator(
    schema_path: Path | str = DEFAULT_EVENT_SCHEMA_PATH,
) -> Callable[[dict[str, Any]], None]:
    """
    Loads schemas/events/state-transition-event.schema.json (resolving actor-context $ref)
    and returns a validator callable compatible with OutboxDispatcher(validator=...).
    """
    path = Path(schema_path)
    schema = _load_json(path)

    resources: list[tuple[str, Resource]] = []
    # Always register the actor schema by $id and by relative URI used in $ref.
    if DEFAULT_ACTOR_SCHEMA_PATH.exists():
        actor_schema = _load_json(DEFAULT_ACTOR_SCHEMA_PATH)
        actor_id = str(actor_schema.get("$id") or DEFAULT_ACTOR_SCHEMA_PATH.as_uri())
        actor_resource = Resource.from_contents(actor_schema)
        resources.append((actor_id, actor_resource))
        resources.append(("../common/actor-context.schema.json", actor_resource))
        resources.append((DEFAULT_ACTOR_SCHEMA_PATH.as_uri(), actor_resource))

    event_id = str(schema.get("$id") or path.as_uri())
    resources.append((event_id, Resource.from_contents(schema)))
    resources.append((path.as_uri(), Resource.from_contents(schema)))

    registry = Registry().with_resources(resources)
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)
    validator = validator_cls(schema, registry=registry)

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
