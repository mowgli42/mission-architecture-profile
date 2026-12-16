# MCP Server

## Overview
Phase A behavior of the MAP MCP server: read-only contract discovery and pure validation over caller-supplied payloads (issue #13). No network, no live stores, no commands.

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
The server SHALL NOT write files, open network connections, query live stores, issue commands, or set `X-Verified-Actor-*` headers.

#### Scenario: Tool surface
- **WHEN** a client lists tools
- **THEN** none accepts an `actor` argument or performs a state-changing command
