# MCP Server

## Overview
Behavior of the MAP MCP server (issue #13). Phase A: read-only contract discovery and pure validation over caller-supplied payloads. Phase B: read-only live queries. Phase C: transition requests, **GATED** (see `docs/mcp-spec-settlement.md` §5). Design: `docs/mcp-server.md`.

## ADDED Requirements

### Requirement: Starts without environment setup
The server SHALL start with `python mcp/server.py` from any working directory without `PYTHONPATH`.

#### Scenario: Plain start
- **GIVEN** a checkout with dependencies installed and `PYTHONPATH` unset
- **WHEN** `python mcp/server.py` is launched and an MCP `initialize` is sent over stdio
- **THEN** the server responds successfully
- **AND** stdout carries only protocol messages

### Requirement: Services discoverable including platform
The server SHALL expose state models for assignment, task and platform from each service's own `TRANSITIONS` and `INITIAL_STATE`.

#### Scenario: Platform state model
- **GIVEN** the platform service state machine module
- **WHEN** a client calls `get_state_model` with `platform`
- **THEN** the result has `ok` true, initial state `AVAILABLE`
- **AND** transitions equal the module's `TRANSITIONS`

#### Scenario: Unknown service
- **WHEN** a client calls `get_state_model` with `mission`
- **THEN** the result has `ok` false and error code `UNKNOWN_SERVICE`
- **AND** `details.allowed` lists `assignment`, `task`, `platform`

### Requirement: Transition validation reuses service tables
The server SHALL validate transitions using the owning service's `TRANSITIONS` without duplicating them.

#### Scenario: Allowed transition
- **WHEN** `validate_transition` is called with `task`, `PLANNED`, `ASSIGNED`
- **THEN** `valid` is true

#### Scenario: Disallowed transition
- **WHEN** `validate_transition` is called with `task`, `COMPLETED`, `PLANNED`
- **THEN** `valid` is false with `reason_code` `NOT_ALLOWED`
- **AND** no state is changed anywhere

#### Scenario: Unknown state
- **WHEN** `validate_transition` is called with `task`, `FLYING`, `ASSIGNED`
- **THEN** `ok` is true, `valid` is false, `reason_code` is `UNKNOWN_CURRENT_STATE`

### Requirement: Payload shape validation
The server SHALL validate caller-supplied envelope, actor and state-transition event JSON against the repository JSON Schemas.

#### Scenario: Invalid actor
- **GIVEN** an actor JSON missing `auth_method`
- **WHEN** `validate_actor` is called
- **THEN** `ok` is true and `valid` is false with a non-empty `error_detail`

#### Scenario: Event with service transition check
- **GIVEN** a schema-valid state-transition event with `transition` from `COMPLETED` to `PLANNED`
- **WHEN** `validate_state_transition_event` is called with `service_name` `task`
- **THEN** `schema_valid` is true and `transition_valid` is false

#### Scenario: Format checking not claimed
- **WHEN** any validator tool returns
- **THEN** `format_checked` is false

### Requirement: Reconstruction from supplied events only
The server SHALL reconstruct entity state from caller-supplied events and always report evidence of incompleteness.

#### Scenario: Gap reported
- **GIVEN** events for an entity whose first version is 2
- **WHEN** `reconstruct_entity` is called
- **THEN** `evidence.incomplete` is true and `evidence.version_gaps` is non-empty

### Requirement: Structured errors, no tracebacks
The server SHALL return structured error objects and never raise raw exceptions or tracebacks to clients.

#### Scenario: Malformed JSON
- **WHEN** `validate_envelope` is called with `{not json`
- **THEN** `ok` is false and error code is `MALFORMED_JSON`
- **AND** the payload is not echoed

#### Scenario: Oversized payload
- **GIVEN** an `events_json` argument larger than 1 MiB
- **WHEN** `reconstruct_entity` is called
- **THEN** error code is `PAYLOAD_TOO_LARGE`

#### Scenario: Unexpected failure
- **GIVEN** an internal exception during a tool call
- **WHEN** the tool returns
- **THEN** error code is `INTERNAL_ERROR` with a generic message and no traceback

### Requirement: Resources are allow-listed
The server SHALL serve only allow-listed `map://` resources and never arbitrary file paths.

#### Scenario: Traversal attempt
- **WHEN** a client reads `map://openspec/..%2F..%2Fetc`
- **THEN** the result is error `UNKNOWN_RESOURCE`
- **AND** no filesystem path is built from the input

#### Scenario: Schema resource
- **WHEN** a client reads `map://schemas/actor-context`
- **THEN** the content is the JSON of `schemas/common/actor-context.schema.json`

### Requirement: Read-only and no identity claims
The server SHALL NOT write files, issue commands, query live stores directly, or set `X-Verified-Actor-*` headers. In Phase A it SHALL NOT open network connections.

#### Scenario: Tool surface
- **WHEN** a client lists tools
- **THEN** none accepts an `actor` argument or performs a state-changing command unless the Phase C gate is satisfied and commands are enabled

### Requirement: Contract consistency checks
The server SHALL expose the service contracts (`contracts/`) read-only and SHALL check message consistency with the same linter CI runs (`map_contracts.lint`), never a second implementation.

#### Scenario: Whole-system check
- **WHEN** a client calls `check_contract_compatibility` with no arguments
- **THEN** it returns the same findings as `python scripts/lint_contracts.py`

#### Scenario: Draft contract checked before a PR
- **GIVEN** a draft contract for a new consumer that requires a field no producer sends
- **WHEN** a client calls `lint_contract_draft`
- **THEN** the result is `valid: false` with C006 naming the producer and field
- **AND** nothing under `contracts/` changes

#### Scenario: Only allow-listed contract files
- **WHEN** a client asks for a contract id that is not a directory under `contracts/` (e.g. `../AGENTS`)
- **THEN** the error code is `UNKNOWN_CONTRACT`

## Phase B — live reads

### Requirement: Live tools are opt-in
The server SHALL register live-read tools only when `MAP_MCP_LIVE_MODE` is `loopback` or `gateway`.

#### Scenario: Default tool list
- **GIVEN** `MAP_MCP_LIVE_MODE` is unset
- **WHEN** a client lists tools
- **THEN** the list equals the Phase A tools

#### Scenario: Loopback host enforced
- **GIVEN** `MAP_MCP_LIVE_MODE` is `loopback` and a service URL has a non-loopback host
- **WHEN** the server starts
- **THEN** a configuration error is written to stderr and live tools are not registered

### Requirement: Reads use only existing GET routes
The server SHALL read live state only through `GET /assignments/{assignment_id}`, `GET /assignments`, `GET /tasks/{task_id}` and `GET /platforms/{platform_id}`.

#### Scenario: Fetch an existing task
- **GIVEN** a task `t-1` exists in the task service
- **WHEN** `get_task` is called with `t-1`
- **THEN** `ok` is true and `record` equals the service's response
- **AND** `read.consistency` is `point_in_time_read` and `read.mcp_request_id` is present

#### Scenario: Path-unsafe identifier
- **WHEN** `get_task` is called with `../x`
- **THEN** the request path uses the percent-encoded identifier
- **AND** no other route is requested

#### Scenario: Unknown entity
- **GIVEN** the service answers 404
- **WHEN** `get_platform` is called
- **THEN** error code is `NOT_FOUND`

### Requirement: Upstream failures are mapped, not echoed
The server SHALL map upstream failures to structured codes without echoing upstream bodies or headers.

#### Scenario: Forbidden
- **GIVEN** the service answers 403
- **WHEN** a live read is made
- **THEN** error code is `UPSTREAM_FORBIDDEN` and `details` has no upstream body

#### Scenario: Timeout
- **GIVEN** the service does not answer within the read timeout
- **WHEN** a live read is made
- **THEN** error code is `UPSTREAM_TIMEOUT`

#### Scenario: Oversized response
- **GIVEN** the response body exceeds 1 MiB
- **WHEN** a live read is made
- **THEN** error code is `RESPONSE_TOO_LARGE`

### Requirement: Live reads are read-only and carry no identity
The server SHALL use only the GET method and SHALL NOT send identity headers.

#### Scenario: No identity headers
- **WHEN** any live tool calls a service
- **THEN** the request method is GET
- **AND** no header begins with `X-Verified-Actor`

### Requirement: Reads carry a correlation id
Every live read SHALL send an `X-Correlation-ID` header and return it in `read.correlation_id`.

#### Scenario: Generated correlation id
- **WHEN** `get_task` is called without `correlation_id`
- **THEN** the request carries an `X-Correlation-ID` that is a new UUID
- **AND** `read.correlation_id` equals it

#### Scenario: Caller correlation id reused
- **WHEN** `get_task` is called with `correlation_id` `corr-123`
- **THEN** the request carries `X-Correlation-ID: corr-123`
- **AND** the service response echoes `X-Correlation-ID: corr-123`

### Requirement: Preflight is advisory
`preflight_transition` SHALL check a target state against the live version and the service `TRANSITIONS` and SHALL NOT change state.

#### Scenario: Preflight
- **GIVEN** a task in `PLANNED` at version 1
- **WHEN** `preflight_transition` is called with `task`, its id and `ASSIGNED`
- **THEN** `valid` is true, `current_version` is 1 and `advisory` is true
- **AND** no POST is made

### Requirement: Lists are bounded
The server SHALL cap list results.

#### Scenario: Truncation
- **GIVEN** the service returns more assignments than `limit`
- **WHEN** `list_assignments` is called
- **THEN** `count` equals `limit` and `truncated` is true

## Phase C — commands (GATED)

> Phase C requirements are **not in force** and no code SHALL implement them until every gate G1–G10 in `docs/mcp-spec-settlement.md` §5 is satisfied.

### Requirement: Commands are disabled by default
The server SHALL NOT register `request_transition` unless `MAP_MCP_COMMANDS_ENABLED` is `true`, live mode is on, and the allow-list is non-empty.

#### Scenario: Disabled
- **GIVEN** `MAP_MCP_COMMANDS_ENABLED` is unset
- **WHEN** a client lists tools
- **THEN** `request_transition` is absent

### Requirement: Dry-run by default
`request_transition` SHALL default to `dry_run` true and SHALL NOT POST in dry-run.

#### Scenario: Dry-run
- **WHEN** `request_transition` is called without `dry_run`
- **THEN** `executed` is false and no POST is made

### Requirement: Owning service decides
The server SHALL request transitions and the owning service SHALL decide authorization, validity and version.

#### Scenario: Rejected by the service
- **GIVEN** the service answers 422 with a string detail
- **WHEN** `request_transition` executes
- **THEN** error code is `TRANSITION_REJECTED`
- **AND** the result never says "approved"

#### Scenario: Local allow-list miss
- **GIVEN** `task:BLOCKED` is not allow-listed
- **WHEN** `request_transition` targets `BLOCKED` on a task
- **THEN** error code is `COMMAND_NOT_PERMITTED` and no network call is made

### Requirement: Optimistic concurrency required
`expected_version` SHALL be required and conflicts surfaced.

#### Scenario: Stale version
- **GIVEN** the entity version differs from `expected_version`
- **WHEN** `request_transition` executes
- **THEN** error code is `CONFLICT_VERSION` and no POST is made

### Requirement: Idempotency and unknown outcome
Commands SHALL carry a machine-generated `command_id` idempotency key (D3), and the server SHALL NOT retry a POST.

#### Scenario: Timeout after send
- **GIVEN** the POST times out
- **WHEN** `request_transition` executes
- **THEN** error code is `OUTCOME_UNKNOWN` with the `command_id`
- **AND** exactly one POST was attempted

#### Scenario: Replay
- **GIVEN** a transition was applied with `command_id` X
- **WHEN** the same `command_id` is sent again
- **THEN** the original result is returned and no second event exists

### Requirement: Explicit causal chain
Executing SHALL require an explicit `causation_id`.

#### Scenario: Missing causation
- **WHEN** `request_transition` is called with `dry_run` false and no `causation_id`
- **THEN** error code is `INVALID_INPUT`

### Requirement: AI request is not authorization
The server SHALL NOT set provenance, accept an actor, or offer any approval tool.

#### Scenario: Tool surface
- **WHEN** a client lists tools with commands enabled
- **THEN** no tool accepts `actor` or `provenance`
- **AND** no tool approves, authorizes or records a decision

#### Scenario: Recorded actor
- **GIVEN** an executed transition
- **WHEN** the service event is read
- **THEN** `actor.kind` is the verified principal's kind and not a tool argument
