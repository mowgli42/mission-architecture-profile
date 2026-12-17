---
contract: platform-service
format: map-contract/1
version: 1.0.0
title: Platform Service
kind: service
owner: platform-service
spiffe_id: spiffe://prod.mission.example/map/platform-service
policy: policies/platform-service.yaml
code: services/platform-service/src/platform_service/main.py
state_machine: services/platform-service/src/platform_service/domain/state_machine.py
externals:
- operator-gateway
- mcp-reader
transport:
  http:
    app: platform_service.main:app
    health: /health/outbox
    correlation_header: X-Correlation-ID
  events:
    channel: transactional outbox (SQLite) -> JSONL sink
    sink_env: PLATFORM_SERVICE_SINK
    delivery: at-least-once
endpoints:
- id: get_platform
  method: GET
  path: /platforms/{platform_id}
  policy_op: get_platform
  enforced: false
  response: PlatformRecord
  success: 200
  errors:
  - 404
- id: create_platform
  method: POST
  path: /platforms
  policy_op: '*'
  enforced: true
  request: CreatePlatformRequest
  response: PlatformCommandResult
  success: 201
  errors:
  - 401
  - 403
  - 409
  - 422
  emits: StateTransitioned
- id: transition_platform
  method: POST
  path: /platforms/{platform_id}/transitions
  policy_op: '*'
  enforced: true
  request: TransitionPlatformRequest
  response: PlatformCommandResult
  success: 200
  errors:
  - 401
  - 403
  - 404
  - 409
  - 422
  emits: StateTransitioned
messages:
- name: CreatePlatformRequest
  kind: request
  sources:
  - pydantic: services/platform-service/src/platform_service/main.py#CreatePlatformRequest
  fields:
  - name: platform_id
    type: string
    required: true
  - name: correlation_id
    type: string
    required: false
    notes: defaults to a random uuid4
  - name: causation_id
    type: string
    required: false
    notes: defaults to a random uuid4
- name: TransitionPlatformRequest
  kind: request
  sources:
  - pydantic: services/platform-service/src/platform_service/main.py#TransitionPlatformRequest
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
- name: PlatformRecord
  kind: response
  sources:
  - code_dict: services/platform-service/src/platform_service/main.py#get_platform
  fields:
  - name: platform_id
    type: string
    required: true
  - name: status
    type: string
    required: true
    ref: platform_status
  - name: version
    type: integer
    required: true
  - name: updated_at
    type: string
    required: true
- name: PlatformCommandResult
  kind: response
  sources:
  - code_dict: services/platform-service/src/platform_service/main.py#create_platform,transition_platform
  - json_schema: schemas/common/actor-context.schema.json
    under: actor
  fields:
  - name: platform_id
    type: string
    required: true
  - name: status
    type: string
    required: true
    ref: platform_status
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
  - code_dict: services/platform-service/src/platform_service/main.py#_build_event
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
    const: platform-service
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
    const: Platform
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

# Platform Service contract

## 1. Purpose

Owns platform (asset) availability (AVAILABLE ⇄ ASSIGNED, UNAVAILABLE). It is the only writer of platform state; every accepted change is written with a StateTransitioned event in the same SQLite transaction (transactional outbox).

States and transitions live only in `services/platform-service/src/platform_service/domain/state_machine.py` (`TRANSITIONS`, `INITIAL_STATE`). The dictionary entry `platform_status` is checked against it.

## 2. How to connect

| Item | Value |
|---|---|
| Transport | HTTP/JSON, FastAPI app `platform_service.main:app` |
| Health | `GET /health/outbox` (outbox pending and dead-letter counts). No other health routes exist. |
| Identity | The service runs as `spiffe://prod.mission.example/map/platform-service`. Callers are a verified actor: auth-middleware request state, or `X-Verified-Actor-Id` / `X-Verified-Actor-Kind` headers set by the trusted gateway (reference and test only, `docs/spiffe-identity.md`). |
| Authorization | `policies/platform-service.yaml`, deny by default. POST routes require operation `*`. GET routes don't check identity yet (P2). |
| Correlation | Send `X-Correlation-ID`. A well-formed value (1–128 chars of `[A-Za-z0-9._:-]`) is echoed on the response. Event correlation comes from the command body, not the header. |
| Events out | Transactional outbox, then a JSONL sink (`PLATFORM_SERVICE_SINK`). At-least-once: consumers dedupe by `event_id`. |

## 3. Endpoints

| Endpoint | Policy op | Request | Response | Success | Errors |
|---|---|---|---|---|---|
| `GET /platforms/{platform_id}` | `get_platform` (not enforced yet, P2) | — | PlatformRecord | 200 | 404 |
| `POST /platforms` | `*` | CreatePlatformRequest | PlatformCommandResult | 201 | 401, 403, 409, 422 |
| `POST /platforms/{platform_id}/transitions` | `*` | TransitionPlatformRequest | PlatformCommandResult | 200 | 401, 403, 404, 409, 422 |

## 4. Messages

### Message: CreatePlatformRequest

Kind: request. Checked against pydantic `services/platform-service/src/platform_service/main.py#CreatePlatformRequest`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `platform_id` | string | yes | `platform_id` |  |
| `correlation_id` | string | no | `correlation_id` | defaults to a random uuid4 |
| `causation_id` | string | no | `causation_id` | defaults to a random uuid4 |

### Message: TransitionPlatformRequest

Kind: request. Checked against pydantic `services/platform-service/src/platform_service/main.py#TransitionPlatformRequest`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `to_state` | string | yes | `transition.to` |  |
| `expected_version` | integer | yes | `expected_version` | optimistic concurrency; must equal the current version |
| `reason` | string | no | `transition.reason` | defaults to "transition_requested" |
| `correlation_id` | string | no | `correlation_id` | defaults to a random uuid4 |
| `causation_id` | string | no | `causation_id` | defaults to a random uuid4 |

### Message: PlatformRecord

Kind: response. Checked against code_dict `services/platform-service/src/platform_service/main.py#get_platform`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `platform_id` | string | yes | `platform_id` |  |
| `status` | string | yes | `platform_status` |  |
| `version` | integer | yes | `version` |  |
| `updated_at` | string | yes | `updated_at` |  |

### Message: PlatformCommandResult

Kind: response. Checked against code_dict `services/platform-service/src/platform_service/main.py#create_platform,transition_platform`; json_schema `schemas/common/actor-context.schema.json` (under `actor`).

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `platform_id` | string | yes | `platform_id` |  |
| `status` | string | yes | `platform_status` |  |
| `version` | integer | yes | `version` |  |
| `event_id` | string | yes | `event_id` | id of the StateTransitioned event written to the outbox |
| `actor` | object | yes | `actor` |  |
| `actor.id` | string | yes | `actor.id` |  |
| `actor.kind` | string | yes | `actor.kind` |  |
| `actor.auth_method` | string | yes | `actor.auth_method` |  |

### Message: StateTransitioned

Kind: event. Checked against json_schema `schemas/events/state-transition-event.schema.json`; code_dict `services/platform-service/src/platform_service/main.py#_build_event`.

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `event_id` | string | yes | `event_id` | uuid4 per event; consumers dedupe on it |
| `event_type` | string | yes | `event_type` | const `StateTransitioned` |
| `schema_version` | string | yes | `schema_version` | const `1` |
| `occurred_at` | string | yes | `occurred_at` | UTC ISO-8601 from the service clock |
| `producer` | string | yes | `producer` | const `platform-service` |
| `correlation_id` | string | yes | `correlation_id` | from the command body; random uuid4 if the caller omits it |
| `causation_id` | string | yes | `causation_id` | from the command body; random uuid4 if the caller omits it |
| `actor.id` | string | yes | `actor.id` | verified principal (SPIFFE id or gateway subject) |
| `actor.kind` | string | yes | `actor.kind` |  |
| `actor.auth_method` | string | yes | `actor.auth_method` |  |
| `entity.type` | string | yes | `entity.type` | const `Platform` |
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
    participant SVC as platform-service
    participant DJ as debrief-service
    GW->>SVC: POST /platforms
    SVC-->>GW: 201 PlatformCommandResult
    SVC-)DJ: StateTransitioned
    GW->>SVC: POST /platforms/{platform_id}/transitions
    SVC-->>GW: 200 PlatformCommandResult
    SVC-)DJ: StateTransitioned
```

Read-only query, for example the MCP server under `mcp-reader`:

```mermaid
sequenceDiagram
    participant R as mcp-reader
    participant SVC as platform-service
    R->>SVC: GET /platforms/{platform_id}
    SVC-->>R: 200 PlatformRecord
```

## 6. Errors

Errors are FastAPI JSON bodies, `{"detail": ...}`. Clients map on the HTTP status, never on the `detail` text.

| Status | When |
|---|---|
| 401 | No verified actor (POST routes) |
| 403 | Actor not allowed by `policies/platform-service.yaml` |
| 404 | Unknown `platform_id` |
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
