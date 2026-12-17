---
contract: assignment-service
format: map-contract/1
version: 1.0.0
title: Assignment Service
kind: service
owner: assignment-service
spiffe_id: spiffe://prod.mission.example/map/assignment-service
policy: policies/assignment-service.yaml
code: services/assignment-service/src/assignment_service/main.py
state_machine: services/assignment-service/src/assignment_service/domain/state_machine.py
externals:
- operator-gateway
- mcp-reader
transport:
  http:
    app: assignment_service.main:app
    health: /health/outbox
    correlation_header: X-Correlation-ID
  events:
    channel: transactional outbox (SQLite) -> JSONL sink
    sink_env: ASSIGNMENT_SERVICE_SINK
    delivery: at-least-once
endpoints:
- id: get_assignment
  method: GET
  path: /assignments/{assignment_id}
  policy_op: get_assignment
  enforced: false
  response: AssignmentRecord
  success: 200
  errors:
  - 404
- id: list_assignments
  method: GET
  path: /assignments
  policy_op: list_assignments
  enforced: false
  params:
  - name: asset_id
    type: string
    required: false
    notes: query filter
  response: AssignmentList
  success: 200
  errors: []
- id: create_assignment
  method: POST
  path: /assignments
  policy_op: '*'
  enforced: true
  request: CreateAssignmentRequest
  response: AssignmentCommandResult
  success: 201
  errors:
  - 401
  - 403
  - 409
  - 422
  emits: StateTransitioned
- id: transition_assignment
  method: POST
  path: /assignments/{assignment_id}/transitions
  policy_op: '*'
  enforced: true
  request: TransitionAssignmentRequest
  response: AssignmentCommandResult
  success: 200
  errors:
  - 401
  - 403
  - 404
  - 409
  - 422
  emits: StateTransitioned
messages:
- name: CreateAssignmentRequest
  kind: request
  sources:
  - pydantic: services/assignment-service/src/assignment_service/main.py#CreateAssignmentRequest
  fields:
  - name: assignment_id
    type: string
    required: true
  - name: task_id
    type: string
    required: true
    notes: not checked against the Task Service
  - name: asset_id
    type: string
    required: true
    notes: not checked against the Platform Service
  - name: correlation_id
    type: string
    required: false
    notes: defaults to a random uuid4
  - name: causation_id
    type: string
    required: false
    notes: defaults to a random uuid4
- name: TransitionAssignmentRequest
  kind: request
  sources:
  - pydantic: services/assignment-service/src/assignment_service/main.py#TransitionAssignmentRequest
  fields:
  - name: to_state
    type: string
    required: true
    ref: transition.to
  - name: expected_version
    type: integer
    required: true
    notes: optimistic concurrency; must equal the current version
  - name: reason
    type: string
    required: false
    ref: transition.reason
    notes: defaults to "transition_requested"
  - name: correlation_id
    type: string
    required: false
    notes: defaults to a random uuid4
  - name: causation_id
    type: string
    required: false
    notes: defaults to a random uuid4
- name: AssignmentRecord
  kind: response
  sources:
  - code_dict: services/assignment-service/src/assignment_service/main.py#get_assignment
  fields:
  - name: assignment_id
    type: string
    required: true
  - name: task_id
    type: string
    required: true
  - name: asset_id
    type: string
    required: true
  - name: status
    type: string
    required: true
    ref: assignment_status
  - name: version
    type: integer
    required: true
  - name: updated_at
    type: string
    required: true
- name: AssignmentList
  kind: response
  sources:
  - code_dict: services/assignment-service/src/assignment_service/main.py#list_assignments_for_asset
  fields:
  - name: assignments
    type: array
    required: true
  - name: assignments[].assignment_id
    type: string
    required: true
  - name: assignments[].task_id
    type: string
    required: true
  - name: assignments[].asset_id
    type: string
    required: true
  - name: assignments[].status
    type: string
    required: true
    ref: assignment_status
  - name: assignments[].version
    type: integer
    required: true
  - name: assignments[].updated_at
    type: string
    required: true
- name: AssignmentCommandResult
  kind: response
  sources:
  - code_dict: services/assignment-service/src/assignment_service/main.py#create_assignment,transition_assignment
  - json_schema: schemas/common/actor-context.schema.json
    under: actor
  fields:
  - name: assignment_id
    type: string
    required: true
  - name: status
    type: string
    required: true
    ref: assignment_status
  - name: version
    type: integer
    required: true
  - name: event_id
    type: string
    required: true
    notes: id of the StateTransitioned event written to the outbox
  - name: actor
    type: object
    required: true
  - name: actor.id
    type: string
    required: true
  - name: actor.kind
    type: string
    required: true
  - name: actor.auth_method
    type: string
    required: true
- name: StateTransitioned
  kind: event
  sources:
  - json_schema: schemas/events/state-transition-event.schema.json
  - code_dict: services/assignment-service/src/assignment_service/main.py#_build_event
  fields:
  - name: event_id
    type: string
    required: true
    notes: uuid4 per event; consumers dedupe on it
  - name: event_type
    type: string
    required: true
    const: StateTransitioned
  - name: schema_version
    type: string
    required: true
    const: '1'
  - name: occurred_at
    type: string
    required: true
    notes: UTC ISO-8601 from the service clock
  - name: producer
    type: string
    required: true
    const: assignment-service
  - name: correlation_id
    type: string
    required: true
    notes: from the command body; random uuid4 if the caller omits it
  - name: causation_id
    type: string
    required: true
    notes: from the command body; random uuid4 if the caller omits it
  - name: actor.id
    type: string
    required: true
    notes: verified principal (SPIFFE id or gateway subject)
  - name: actor.kind
    type: string
    required: true
  - name: actor.auth_method
    type: string
    required: true
  - name: entity.type
    type: string
    required: true
    const: Assignment
  - name: entity.id
    type: string
    required: true
  - name: transition.from
    type: string
    required: true
    notes: '"NONE" on the creation event'
  - name: transition.to
    type: string
    required: true
  - name: transition.reason
    type: string
    required: true
    notes: free text; creation uses a fixed reason
  - name: version
    type: integer
    required: true
    notes: entity version after this transition; 1 on create
produces:
- StateTransitioned
consumes: []
---

<!-- Machine-checked: the YAML front matter is the source of truth; the tables below must list the same fields (lint rule C012). Format: contracts/README.md -->

# Assignment Service contract

## 1. Purpose

Owns asset-to-task assignments and their lifecycle (REQUESTED → ASSIGNED → RELEASED, or CANCELLED). It is the only writer of assignment state; every accepted change is written with a StateTransitioned event in the same SQLite transaction (transactional outbox).

States and transitions live only in `services/assignment-service/src/assignment_service/domain/state_machine.py` (`TRANSITIONS`, `INITIAL_STATE`). The dictionary entry `assignment_status` is checked against it.

## 2. How to connect

| Item | Value |
|---|---|
| Transport | HTTP/JSON, FastAPI app `assignment_service.main:app` |
| Health | `GET /health/outbox` (outbox pending and dead-letter counts). No other health routes exist. |
| Identity | The service runs as `spiffe://prod.mission.example/map/assignment-service`. Callers are a verified actor: auth-middleware request state, or `X-Verified-Actor-Id` / `X-Verified-Actor-Kind` headers set by the trusted gateway (reference and test only, `docs/spiffe-identity.md`). |
| Authorization | `policies/assignment-service.yaml`, deny by default. POST routes require operation `*`. GET routes don't check identity yet (P2). |
| Correlation | Send `X-Correlation-ID`. A well-formed value (1–128 chars of `[A-Za-z0-9._:-]`) is echoed on the response. Event correlation comes from the command body, not the header. |
| Events out | Transactional outbox, then a JSONL sink (`ASSIGNMENT_SERVICE_SINK`). At-least-once: consumers dedupe by `event_id`. |

## 3. Endpoints

| Endpoint | Policy op | Request | Response | Success | Errors |
|---|---|---|---|---|---|
| `GET /assignments/{assignment_id}` | `get_assignment` (not enforced yet, P2) | — | AssignmentRecord | 200 | 404 |
| `GET /assignments` | `list_assignments` (not enforced yet, P2) | — | AssignmentList | 200 | — |
| `POST /assignments` | `*` | CreateAssignmentRequest | AssignmentCommandResult | 201 | 401, 403, 409, 422 |
| `POST /assignments/{assignment_id}/transitions` | `*` | TransitionAssignmentRequest | AssignmentCommandResult | 200 | 401, 403, 404, 409, 422 |

Query parameter on `GET /assignments`: `asset_id` (optional, dictionary ref `asset_id`).

## 4. Messages

### Message: CreateAssignmentRequest

Kind: request. Checked against pydantic `services/assignment-service/src/assignment_service/main.py#CreateAssignmentRequest`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `assignment_id` | string | yes | `assignment_id` |  |
| `task_id` | string | yes | `task_id` | not checked against the Task Service |
| `asset_id` | string | yes | `asset_id` | not checked against the Platform Service |
| `correlation_id` | string | no | `correlation_id` | defaults to a random uuid4 |
| `causation_id` | string | no | `causation_id` | defaults to a random uuid4 |

### Message: TransitionAssignmentRequest

Kind: request. Checked against pydantic `services/assignment-service/src/assignment_service/main.py#TransitionAssignmentRequest`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `to_state` | string | yes | `transition.to` |  |
| `expected_version` | integer | yes | `expected_version` | optimistic concurrency; must equal the current version |
| `reason` | string | no | `transition.reason` | defaults to "transition_requested" |
| `correlation_id` | string | no | `correlation_id` | defaults to a random uuid4 |
| `causation_id` | string | no | `causation_id` | defaults to a random uuid4 |

### Message: AssignmentRecord

Kind: response. Checked against code_dict `services/assignment-service/src/assignment_service/main.py#get_assignment`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `assignment_id` | string | yes | `assignment_id` |  |
| `task_id` | string | yes | `task_id` |  |
| `asset_id` | string | yes | `asset_id` |  |
| `status` | string | yes | `assignment_status` |  |
| `version` | integer | yes | `version` |  |
| `updated_at` | string | yes | `updated_at` |  |

### Message: AssignmentList

Kind: response. Checked against code_dict `services/assignment-service/src/assignment_service/main.py#list_assignments_for_asset`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `assignments` | array | yes | `assignments` |  |
| `assignments[].assignment_id` | string | yes | `assignments[].assignment_id` |  |
| `assignments[].task_id` | string | yes | `assignments[].task_id` |  |
| `assignments[].asset_id` | string | yes | `assignments[].asset_id` |  |
| `assignments[].status` | string | yes | `assignment_status` |  |
| `assignments[].version` | integer | yes | `assignments[].version` |  |
| `assignments[].updated_at` | string | yes | `assignments[].updated_at` |  |

### Message: AssignmentCommandResult

Kind: response. Checked against code_dict `services/assignment-service/src/assignment_service/main.py#create_assignment,transition_assignment`; json_schema `schemas/common/actor-context.schema.json` (under `actor`).

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `assignment_id` | string | yes | `assignment_id` |  |
| `status` | string | yes | `assignment_status` |  |
| `version` | integer | yes | `version` |  |
| `event_id` | string | yes | `event_id` | id of the StateTransitioned event written to the outbox |
| `actor` | object | yes | `actor` |  |
| `actor.id` | string | yes | `actor.id` |  |
| `actor.kind` | string | yes | `actor.kind` |  |
| `actor.auth_method` | string | yes | `actor.auth_method` |  |

### Message: StateTransitioned

Kind: event. Checked against json_schema `schemas/events/state-transition-event.schema.json`; code_dict `services/assignment-service/src/assignment_service/main.py#_build_event`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `event_id` | string | yes | `event_id` | uuid4 per event; consumers dedupe on it |
| `event_type` | string | yes | `event_type` | const `StateTransitioned` |
| `schema_version` | string | yes | `schema_version` | const `1` |
| `occurred_at` | string | yes | `occurred_at` | UTC ISO-8601 from the service clock |
| `producer` | string | yes | `producer` | const `assignment-service` |
| `correlation_id` | string | yes | `correlation_id` | from the command body; random uuid4 if the caller omits it |
| `causation_id` | string | yes | `causation_id` | from the command body; random uuid4 if the caller omits it |
| `actor.id` | string | yes | `actor.id` | verified principal (SPIFFE id or gateway subject) |
| `actor.kind` | string | yes | `actor.kind` |  |
| `actor.auth_method` | string | yes | `actor.auth_method` |  |
| `entity.type` | string | yes | `entity.type` | const `Assignment` |
| `entity.id` | string | yes | `entity.id` |  |
| `transition.from` | string | yes | `transition.from` | "NONE" on the creation event |
| `transition.to` | string | yes | `transition.to` |  |
| `transition.reason` | string | yes | `transition.reason` | free text; creation uses a fixed reason |
| `version` | integer | yes | `version` | entity version after this transition; 1 on create |

## 5. Sequence diagrams

Create and transition through the gateway. The event reaches the debrief journal asynchronously.

```mermaid
sequenceDiagram
    participant GW as operator-gateway
    participant SVC as assignment-service
    participant DJ as debrief-service
    GW->>SVC: POST /assignments
    SVC-->>GW: 201 AssignmentCommandResult
    SVC-)DJ: StateTransitioned
    GW->>SVC: POST /assignments/{assignment_id}/transitions
    SVC-->>GW: 200 AssignmentCommandResult
    SVC-)DJ: StateTransitioned
```

Read-only query, for example the MCP server under `mcp-reader`:

```mermaid
sequenceDiagram
    participant R as mcp-reader
    participant SVC as assignment-service
    R->>SVC: GET /assignments/{assignment_id}
    SVC-->>R: 200 AssignmentRecord
```

## 6. Errors

Errors are FastAPI JSON bodies, `{"detail": ...}`. Clients map on the HTTP status, never on the `detail` text.

| Status | When |
|---|---|
| 401 | No verified actor (POST routes) |
| 403 | Actor not allowed by `policies/assignment-service.yaml` |
| 404 | Unknown `assignment_id` |
| 409 | Create: the id already exists. Transition: `expected_version` is stale |
| 422 | The body fails validation, or the state machine rejects the transition |

## 7. Versioning and compatibility

- The contract version is semver. Adding an optional field is a minor change. Removing or renaming a field, changing its type, or making an optional field required is a major change, and every consumer contract must be updated in the same PR.
- `StateTransitioned` follows `schemas/events/state-transition-event.schema.json` (`schema_version` "1"). The schema forbids unknown top-level fields, so a new event field goes into the schema first.
- Consumers must ignore unknown response fields and dedupe events by `event_id`.

## 8. Known gaps (not contract promises)

- `SERVICE.md` lists `command_id`, reason codes and timestamps on commands. The code has none of them (settlement F7), so this contract leaves them out.
- GET routes don't enforce the named read operations in the policy file yet (P2).
- `correlation_id` and `causation_id` default to random uuids, so causation chains only mean something when the caller supplies them.
