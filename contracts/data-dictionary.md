---
dictionary: map
format: map-contract/1
version: 1.0.0
fields:
  event_id:
    type: string
    meaning: Unique id of one event. Consumers dedupe on it (at-least-once delivery).
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
    format: uuid
  event_type:
    type: string
    meaning: Stable event type name, e.g. StateTransitioned.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  schema_version:
    type: string
    meaning: Version of the event schema the payload follows.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  occurred_at:
    type: string
    meaning: When the fact happened, UTC.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
    format: date-time
  producer:
    type: string
    meaning: Contract id of the emitting service (e.g. task-service).
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  correlation_id:
    type: string
    meaning: Groups every message of one operation or mission thread. Also carried as the X-Correlation-ID HTTP header on reads.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  causation_id:
    type: string
    meaning: Id of the message that caused this one.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  actor.id:
    type: string
    meaning: Verified principal that caused the change (SPIFFE id or gateway subject).
    owner: schemas/common/actor-context.schema.json
  actor.kind:
    type: string
    meaning: Kind of the verified principal.
    owner: schemas/common/actor-context.schema.json
    enum_from: schemas/common/actor-context.schema.json#/properties/kind/enum
  actor.auth_method:
    type: string
    meaning: How the principal was authenticated (e.g. mtls-svid, gateway_header).
    owner: schemas/common/actor-context.schema.json
  actor:
    type: object
    meaning: 'Verified actor context: actor.id, actor.kind, actor.auth_method.'
    owner: schemas/common/actor-context.schema.json
  entity.type:
    type: string
    meaning: Aggregate type the event is about.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
    enum:
    - Assignment
    - Platform
    - Task
  entity.id:
    type: string
    meaning: Id of the aggregate the event is about.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  transition.from:
    type: string
    meaning: State before the transition, or NONE on creation. Values are the owning entity's states.
    owner: schemas/events/state-transition-event.schema.json
  transition.to:
    type: string
    meaning: State after the transition. Values are the owning entity's states; commands send it as to_state.
    owner: schemas/events/state-transition-event.schema.json
  transition.reason:
    type: string
    meaning: Free-text reason for the transition; commands send it as reason.
    owner: schemas/events/state-transition-event.schema.json
  version:
    type: integer
    meaning: Entity version after the change; starts at 1 and increases by 1 per accepted transition.
    owner: MAP common envelope (schemas/common/event-envelope.schema.json)
  expected_version:
    type: integer
    meaning: Version the caller believes is current; a mismatch is rejected with 409 (optimistic concurrency).
    owner: owning service
  updated_at:
    type: string
    meaning: When the owning service last changed the record, UTC.
    owner: owning service
    format: date-time
  task_id:
    type: string
    meaning: Task identifier, assigned by the creator.
    owner: task-service
  title:
    type: string
    meaning: Human-readable task title.
    owner: task-service
  task_status:
    type: string
    meaning: Current task state.
    owner: task-service
    enum_from: services/task-service/src/task_service/domain/state_machine.py#TRANSITIONS
  assignment_id:
    type: string
    meaning: Assignment identifier, assigned by the creator.
    owner: assignment-service
  asset_id:
    type: string
    meaning: Asset (platform) the assignment requests. Not cross-checked against platform-service.
    owner: assignment-service
  assignment_status:
    type: string
    meaning: Current assignment state.
    owner: assignment-service
    enum_from: services/assignment-service/src/assignment_service/domain/state_machine.py#TRANSITIONS
  assignments:
    type: array
    meaning: List of assignment records.
    owner: assignment-service
  platform_id:
    type: string
    meaning: Platform identifier, assigned by the creator.
    owner: platform-service
  platform_status:
    type: string
    meaning: Current platform availability state.
    owner: platform-service
    enum_from: services/platform-service/src/platform_service/domain/state_machine.py#TRANSITIONS
---

<!-- Machine-checked: the YAML front matter is the source of truth; the tables below must list the same fields (lint rule C012). Format: contracts/README.md -->

# MAP data dictionary

Each shared field is defined once here. Every field in every contract references one entry (by default its own name) and must agree with it on type, format, units and allowed values. Entries with `enum_from` take their allowed values from code or a JSON Schema, so the dictionary can't drift from the implementation.

Names are dotted paths into the message (`actor.id`); `[]` marks list items in contracts, not here.

| Name | Type | Format | Units | Allowed values | Meaning | Owner |
|---|---|---|---|---|---|---|
| `event_id` | string | uuid | — | — | Unique id of one event. Consumers dedupe on it (at-least-once delivery). | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `event_type` | string | — | — | — | Stable event type name, e.g. StateTransitioned. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `schema_version` | string | — | — | — | Version of the event schema the payload follows. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `occurred_at` | string | date-time | — | — | When the fact happened, UTC. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `producer` | string | — | — | — | Contract id of the emitting service (e.g. task-service). | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `correlation_id` | string | — | — | — | Groups every message of one operation or mission thread. Also carried as the X-Correlation-ID HTTP header on reads. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `causation_id` | string | — | — | — | Id of the message that caused this one. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `actor.id` | string | — | — | — | Verified principal that caused the change (SPIFFE id or gateway subject). | schemas/common/actor-context.schema.json |
| `actor.kind` | string | — | — | from `schemas/common/actor-context.schema.json#/properties/kind/enum` | Kind of the verified principal. | schemas/common/actor-context.schema.json |
| `actor.auth_method` | string | — | — | — | How the principal was authenticated (e.g. mtls-svid, gateway_header). | schemas/common/actor-context.schema.json |
| `actor` | object | — | — | — | Verified actor context: actor.id, actor.kind, actor.auth_method. | schemas/common/actor-context.schema.json |
| `entity.type` | string | — | — | Assignment, Platform, Task | Aggregate type the event is about. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `entity.id` | string | — | — | — | Id of the aggregate the event is about. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `transition.from` | string | — | — | — | State before the transition, or NONE on creation. Values are the owning entity's states. | schemas/events/state-transition-event.schema.json |
| `transition.to` | string | — | — | — | State after the transition. Values are the owning entity's states; commands send it as to_state. | schemas/events/state-transition-event.schema.json |
| `transition.reason` | string | — | — | — | Free-text reason for the transition; commands send it as reason. | schemas/events/state-transition-event.schema.json |
| `version` | integer | — | — | — | Entity version after the change; starts at 1 and increases by 1 per accepted transition. | MAP common envelope (schemas/common/event-envelope.schema.json) |
| `expected_version` | integer | — | — | — | Version the caller believes is current; a mismatch is rejected with 409 (optimistic concurrency). | owning service |
| `updated_at` | string | date-time | — | — | When the owning service last changed the record, UTC. | owning service |
| `task_id` | string | — | — | — | Task identifier, assigned by the creator. | task-service |
| `title` | string | — | — | — | Human-readable task title. | task-service |
| `task_status` | string | — | — | from `services/task-service/src/task_service/domain/state_machine.py#TRANSITIONS` | Current task state. | task-service |
| `assignment_id` | string | — | — | — | Assignment identifier, assigned by the creator. | assignment-service |
| `asset_id` | string | — | — | — | Asset (platform) the assignment requests. Not cross-checked against platform-service. | assignment-service |
| `assignment_status` | string | — | — | from `services/assignment-service/src/assignment_service/domain/state_machine.py#TRANSITIONS` | Current assignment state. | assignment-service |
| `assignments` | array | — | — | — | List of assignment records. | assignment-service |
| `platform_id` | string | — | — | — | Platform identifier, assigned by the creator. | platform-service |
| `platform_status` | string | — | — | from `services/platform-service/src/platform_service/domain/state_machine.py#TRANSITIONS` | Current platform availability state. | platform-service |

## Adding or changing an entry

- Add an entry before the first contract uses it. Use the owner's vocabulary, and don't add a second name for an existing meaning.
- Changing an entry's type, units or allowed values is a breaking change for every contract that references it; the linter lists them.
- `units` is required for any numeric quantity with a physical or probabilistic meaning (e.g. `probability 0..1`, `m/s`). None of the current reference fields has units.
