# MAP MCP Server — Design

**Status**: Draft (design for Phase A). Gate: issue #13 (parent #6).
**Audience**: an implementer who has only this repo and `docs/mcp-build-spec.md`.
**Rule**: everything below is grounded in repo files. Anything not defined in the repo is listed in §13 as an open question and is not invented.

## 1. Purpose and non-goals

**Purpose.** Give AI coding agents interactive, read-only access to MAP's normative contracts, and let them check candidate artifacts against those contracts before writing code. This is the "interactive discovery, validation, and diagnostic" role in MMA-001 §5.

| In scope (Phase A) | Non-goals |
|---|---|
| Serve repo specs, schemas, templates and state models | Owning or caching mission truth or any authoritative state |
| Pure validation of caller-supplied payloads (event, envelope, actor, transition) | Connecting to services, SQLite stores, the outbox or the journal |
| Reconstruction from caller-supplied events (`debrief.reconstruct`) | Issuing commands or mutating anything |
| Structured, never-raising errors | Authenticating humans or agents (that is operator-gateway) |
| | Replacing the Skill (MMA-001 §5: the Skill MUST work without MCP) |
| | Inventing routes, event types or schemas (`AGENTS.md`) |
| | Being the CI conformance gate (#18 owns that; tools may be reused there later) |

## 2. Placement in the component taxonomy

Vocabulary is from `docs/component-taxonomy.md`. The MCP server is an **agent-facing adapter surface**. It is a read-only presentation of repo contracts plus pure functions. It matches none of the four kinds in the §4 decision tree:

| Decision-tree step | Answer for MCP server |
|---|---|
| 1. Talks to a device, sensor or effector? | No → not `sensor_interface` |
| 2. Owns lifecycle of a managed platform entity? | No → not `platform_domain_service` |
| 3. Isolates or translates to elements external to the Mission Package? | No → not `isolator` |
| 4. Otherwise → `domain_service` | Not applicable. A `domain_service` owns authoritative data and this server owns none. |

`docs/component-taxonomy.md` §2 lists it as a vocabulary row only; it is not a fifth kind (see §13 Q1).

Distinctions that must be preserved, using the three "gateway-ish" words from the taxonomy:

| Term | MCP server is it? | Why |
|---|---|---|
| OMS **Isolator** | **No** | It is not a Mission Package boundary UoR and does no format, protocol or policy conversion toward external systems. |
| UCI **Gateway Capability** | **No** | It is not a message processor or product disseminator and does not use the `GatewayCapability` / `GatewayCommand` family. |
| SPIFFE **operator-gateway** (`docs/spiffe-identity.md`) | **No** | It does not authenticate callers, strip `X-Verified-Actor-*` headers or inject `VerifiedActorContext`. Phase B must go *through* the operator-gateway. |
| OMS Subsystem, Adapter, Service, Platform | **No** | Not an OMS UoR. Do not call it a "gateway", and do not call it the MAP Platform Service. |

It also never owns mission truth: every authoritative element stays with its owning service (Principle 1, Rule 1). This is the §6.1 checklist, filled in:

```markdown
- Proposed name: MAP MCP server (mcp/server.py)
- Kind: none of the four (agent-facing adapter surface; see §13 Q1)
- Optional schema role: none
- OMS element analogy: none
- Decision-tree step that matched: none (steps 1–3 no; step 4 not applicable — owns no authoritative data)
- Authoritative data this component owns: none
- Authoritative data this component must NEVER own: any Mission/Task/Assignment/Platform state, journal, outbox, actor identity
- Upstream trust boundary: local MCP client over stdio (developer trust) in Phase A
- Downstream consumers: AI coding agents / MCP clients
- Correlation: Phase A emits no events, so none. Phase B: see §7.
- Distinct from nearby kinds: not an Isolator, not a UCI Gateway Capability, not operator-gateway
```

## 3. Phased scope

| Phase | Scope | Status |
|---|---|---|
| **A** | Read-only spec/contract discovery and pure validation over caller-supplied payloads. No network and no live stores. Implements the first part of issue #13 item 1 that is feasible against current contracts (envelope, actor, state-transition shapes). | **Build now** |
| **B** | Read-only queries against live services, **only** via operator-gateway. | Not specified. Requires the live query surfaces and the identity decision (§13 Q4, Q5). |
| **C** | Commands (state-changing). | **Out of scope.** |

**Why Phase C is out of scope.**
- Issue #13 gate: do not expand MCP as the primary workstream until the envelope, mission-thread and progress/auth baselines from sibling issues are stable. Automating unstable contracts would encode today's inconsistencies (§12).
- Commands mutate authoritative state, and only the owning service decides validity (MMA-001 Rule 1, spiffe Rule A). Authorization granularity is unresolved (#9). Outbox and journal durability are unresolved (#10, #16).
- Per `openspec/specs/mission-thread`, an AI recommendation must not become an authorization by acceptance alone. A command tool would risk exactly that conflation.
- Reopen only when #13's gate is lifted by the maintainer.

Issue #13 items 2–4 (CI checks, mission-thread evidence, Skill templates) are not part of this server's Phase A. Item 1's "ownership claims" is deferred (§13 Q3).

## 4. Capability catalogue (Phase A)

Service-name keys are `assignment`, `task` and `platform`. Aliases `assignment-service`, `task-service` and `platform-service` are accepted. The first three keys match the existing tool convention; `platform` is new. Every tool returns a dict: `{"ok": true, ...}` on success, otherwise the error object in §8. Exact signatures and shapes are in `docs/mcp-build-spec.md`.

### 4.1 Tools

| Tool | Input | Output (summary) | Backing |
|---|---|---|---|
| `list_services` | none | known services, with kind, SERVICE.md path, initial state | `docs/service-responsibilities.md` kinds; three `state_machine.py` modules |
| `get_rules` | none | MMA-001 text | `docs/MMA-001-principles.md` |
| `get_service_template` | `service_name` | SERVICE.md text | `services/<name>-service/SERVICE.md` |
| `get_state_model` | `service_name` | states, initial state, transitions, terminal states | per-service `domain/state_machine.py` (`TRANSITIONS`, `INITIAL_STATE`) |
| `get_event_schema` | `schema_name="state-transition"` | JSON Schema | allow-listed `schemas/**` files |
| `list_contracts` | none | allow-listed resource URIs and descriptions | the resource allow-list (§4.2) |
| `validate_transition` | `service_name`, `current_state`, `target_state` | `valid`, reason code, allowed targets | per-service `TRANSITIONS` via `services/common/state_machine.assert_allowed_transition` |
| `validate_envelope` | `event_json` | `valid`, error detail | `schemas/common/event-envelope.schema.json` via `services/common/schema_validation.build_event_schema_validator` |
| `validate_actor` | `actor_json` | `valid`, error detail | `schemas/common/actor-context.schema.json` via the same module |
| `validate_state_transition_event` | `event_json`, `service_name=None` | `valid`, error detail; with `service_name`, also checks `transition.from→to` | `schemas/events/state-transition-event.schema.json`, plus `TRANSITIONS` |
| `reconstruct_entity` | `entity_id`, `events_json`, `as_of=None`, `entity_type=None` | entity state, evidence, causal links, external causation refs | `debrief/reconstruct.py::reconstruct_from_events` |

### 4.2 Resources (URI scheme `map://`, allow-list only)

| URI | Backing file | MIME |
|---|---|---|
| `map://docs/mma-001` | `docs/MMA-001-principles.md` | text/markdown |
| `map://docs/mma-002` | `docs/MMA-002-mission-thread-architecture.md` | text/markdown |
| `map://docs/component-taxonomy` | `docs/component-taxonomy.md` | text/markdown |
| `map://docs/service-responsibilities` | `docs/service-responsibilities.md` | text/markdown |
| `map://docs/spiffe-identity` | `docs/spiffe-identity.md` | text/markdown |
| `map://docs/standards-routing` | `docs/standards-routing.md` | text/markdown |
| `map://docs/uci-message-map` | `docs/uci-message-map.md` | text/markdown |
| `map://skill/map-skill` | `skills/map-skill.md` | text/markdown |
| `map://schemas/{name}` | `name` ∈ `event-envelope`, `actor-context` (`schemas/common/`); `state-transition-event`, `mission-event` (`schemas/events/`); `service-contract` (`schemas/contracts/`) | application/json |
| `map://services/{service}/service-md` | `services/<service>-service/SERVICE.md` | text/markdown |
| `map://services/{service}/state-model` | generated from `TRANSITIONS` / `INITIAL_STATE` | application/json |
| `map://openspec/{capability}` | `openspec/specs/<capability>/spec.md`, `capability` ∈ the immediate subdirectories of `openspec/specs/` that contain `spec.md` | text/markdown |

A listed file that is missing returns `CONTRACT_FILE_MISSING` and does not break the server.

### 4.3 Prompts (text built from repo files; no invented content)

| Prompt | Args | Purpose |
|---|---|---|
| `classify_component` | `name`, `description` | Embeds the taxonomy §4 decision tree and the §6.1 checklist, and asks the agent to fill it. |
| `new_service_workflow` | `service_name` | Embeds the 10-step "Before Implementing a Service" workflow from `skills/map-skill.md`. |
| `review_event_payload` | `event_json` | Instructs the agent to call `validate_envelope`, `validate_state_transition_event` and `reconstruct_entity`, and to report results without asserting more than the tools returned. |

## 5. Contracts and schemas used

| Path | Use |
|---|---|
| `schemas/common/event-envelope.schema.json` | `validate_envelope` |
| `schemas/common/actor-context.schema.json` | `validate_actor` (also `$ref`'d by the event schemas) |
| `schemas/events/state-transition-event.schema.json` | `validate_state_transition_event`, `get_event_schema` default |
| `schemas/events/mission-event.schema.json` | served as a schema resource only; no Phase A validator tool (§13 Q6) |
| `schemas/contracts/service-contract.schema.json` | served as a schema resource only |
| `services/common/schema_validation.py` | `build_event_schema_validator(schema_path)`; `EventSchemaValidationError` |
| `services/common/state_machine.py` | `assert_allowed_transition`; `InvalidTransitionError` |
| `services/{assignment-service,task-service,platform-service}/src/*/domain/state_machine.py` | `TRANSITIONS`, `INITIAL_STATE` |
| `debrief/reconstruct.py` | `reconstruct_from_events` |
| `docs/spiffe-identity.md`, `services/common/identity.py` | Phase B identity rules (reference only; Phase A does not import `identity.py`) |

## 6. Authn / authz

| Mode | Rule |
|---|---|
| **Phase A, stdio** | The caller is the local process that launched the server. This is developer trust, with no identity claims made or accepted. Phase A has no state-changing operations, so no authorization decisions arise. The server MUST NOT fabricate an actor. |
| **Phase B** | Calls to live services MUST go through the `operator-gateway` SPIFFE ID (`spiffe://<trust-domain>/map/operator-gateway`). `policies/{assignment,task,platform}-service.yaml` allow it `"*"`; `debrief-service` is the read-only identity (`get_assignment`, `list_assignment_events`, `get_task`, `list_task_events`, `get_platform`). An MCP read path should get a read-only allow-list, not `"*"` (§13 Q4). |
| **Header forging** | The server MUST NOT set or forward `X-Verified-Actor-Id` / `X-Verified-Actor-Kind`. Those headers are a local/test stand-in only (`services/common/identity.py`), and production ingress strips them. |
| **Actor provenance (Rule D)** | Any actor on an event comes from the verified peer identity or the gateway-resolved principal, never from the request body or tool arguments. A tool must not accept an `actor` argument that is then written anywhere as a verified actor. In Phase A the `actor` objects the validators see are caller-supplied *data under test*, not identity. |
| **Default deny** | Phase B inherits Rule B: an ID not explicitly allowed is rejected with 403. |

Whether the MCP process gets its own SPIFFE ID or sits behind operator-gateway is not defined in the repo (§13 Q4). Do not invent a SPIFFE ID or path for it.

## 7. Correlation (Phase B note)

Phase A emits no events. For Phase B, any outbound query should carry a `correlation_id` (Principle 3). The mechanism is undefined (§13 Q5).

## 8. Error handling

- Every tool wraps its body so no exception propagates. Failures return the structured object below. Tracebacks are never returned, and are logged to **stderr** only (stdout is the stdio protocol channel, so no `print`).
- Validation *failure* is a successful call: `{"ok": true, "valid": false, ...}`. Errors are for bad calls, not bad payloads.

```json
{"ok": false, "error": {"code": "UNKNOWN_SERVICE", "message": "...", "details": {"allowed": ["assignment","task","platform"]}}}
```

| Code | Trigger |
|---|---|
| `UNKNOWN_SERVICE` | `service_name` not in `assignment`, `task`, `platform` (after alias normalization) |
| `UNKNOWN_SCHEMA` | `schema_name` not allow-listed |
| `UNKNOWN_RESOURCE` | URI or template parameter not allow-listed |
| `MALFORMED_JSON` | `json.loads` failed |
| `INVALID_INPUT` | wrong JSON type (e.g. events not a list, event not an object), empty or oversized argument |
| `PAYLOAD_TOO_LARGE` | size limit exceeded |
| `CONTRACT_FILE_MISSING` | allow-listed backing file absent |
| `INTERNAL_ERROR` | anything unexpected (generic message, no traceback) |

Size limits are in the build spec. Defaults: 1 MiB per JSON argument, 10,000 events, 128-char identifiers.

## 9. Validation

- **Schema validation** reuses `services/common/schema_validation.build_event_schema_validator`. It already resolves the `../common/actor-context.schema.json` `$ref`, and the same relative `$ref` resolves for the envelope and mission-event schemas. Do not copy the registry logic. The validator raises `EventSchemaValidationError` with one joined message; the tools return it in `error_detail`.
- **Transition validation** reuses each service's `TRANSITIONS` and `services.common.state_machine.assert_allowed_transition`. **No transition table may be duplicated** in `mcp/` or `map_mcp/`.
- `validate_state_transition_event` with `service_name` checks `transition.from → transition.to`. It does **not** infer the service from `entity.type`, because no entity-type→service mapping is defined (§13 Q2).
- Validators do not enable JSON Schema `format` checking (§12). The server must say so in tool output (`"format_checked": false`) and must not claim `uuid` or `date-time` conformance.
- `reconstruct_entity` does not schema-validate input. It reports `evidence` (gaps, duplicates, missing fields) as `reconstruct_from_events` computes it, and always passes `evidence.incomplete` through (Principle 5).

## 10. Security

| Concern | Control |
|---|---|
| Path traversal | Resources and `get_*` tools map **names → fixed paths** from an in-code allow-list. Arbitrary paths, `..`, absolute paths and URI-encoded forms are never joined to the filesystem. Input not exactly in the allow-list → `UNKNOWN_RESOURCE` / `UNKNOWN_SERVICE` / `UNKNOWN_SCHEMA`. The `openspec/{capability}` name additionally must match `^[a-z0-9][a-z0-9-]*$` before the directory listing is consulted. |
| Secrets | Never read `.env`, `*.pem`, `*.key` or `policies/` (not allow-listed). `AGENTS.md` prohibits committing keys. |
| Write access | None. No file writes, no subprocesses, no network, no DB. |
| Resource exhaustion | Size and count limits (§8). Files over the cap are refused. |
| Untrusted input | Caller JSON is data only (never `eval`ed, never used as a path). Reconstruction output is serialized from dataclasses, not echoed raw. |
| stdout hygiene | Nothing but the MCP protocol on stdout. |

## 11. Testing approach

- **pytest, direct**: call the pure tool functions in `map_mcp/` (no SDK needed) for the happy path, every error code, size limits and allow-list rejection.
- **In-process MCP client**: build the server via `build_server()` and list tools, resources and prompts, then call a tool through the SDK. Use FastMCP's async `list_tools` / `call_tool`, or the SDK's in-memory client session helper (verify against the pinned `mcp` 1.x). Drive async code with `asyncio.run`, so no extra plugin is required.
- **Bootstrap test**: subprocess `python mcp/server.py` from the repo root with no `PYTHONPATH`, and assert a clean stdio `initialize`. Repeat from another cwd.
- **OpenSpec**: Gherkin scenarios in `openspec/specs/mcp-server/spec.md`. Each scenario maps to ≥1 test. Spec and code must agree (`AGENTS.md`: do not edit scenarios to a hoped-for future).
- Verify per `AGENTS.md` "Spec / schema" row: matching scenario true, JSON Schema validates.

## 12. Known repo issues relevant to MCP (checked on `main` @ 2c80b66)

| Issue | Evidence |
|---|---|
| `mcp/server.py` fails on start without `PYTHONPATH` | Imports `assignment_service` on line 4, before the `sys.path` inserts on lines 9–10 → `ModuleNotFoundError`. |
| No platform model in the current server | `get_state_model` / `validate_transition` only know `assignment` and `task`; `services/platform-service/.../domain/state_machine.py` exists. |
| Stale conformance test | `tests/conformance/test_conformance.py` fails collection: imports `assignment_service.application`, which #19 removed. The other 18 conformance + debrief tests pass. |
| `event_type` naming conflict | Schema fixes `const "StateTransitioned"` and all three `main.py` emit it; assignment/task `SERVICE.md` and `openspec/specs/assignment-lifecycle` say `AssignmentStateChanged` / `TaskStateChanged` (§13 Q7). |
| Format checking off | `build_event_schema_validator` passes no `format_checker`; uuid/date-time are unchecked. |
| Python version drift | `IMPLEMENTATION-README.md` says 3.12; this spec targets 3.13. |
| No machine-readable ownership registry | Ownership is prose in `SERVICE.md` / `docs/service-responsibilities.md`; blocks #13 "ownership claims". |

Checked and fine: `build_event_schema_validator` compiles `event-envelope`, `mission-event` and `actor-context` and resolves the actor `$ref` for each. `debrief/` has no `__init__.py`; `from debrief.reconstruct import …` works as a namespace package once the repo root is on `sys.path`.

## 13. Open questions for the maintainer

| # | Question |
|---|---|
| Q1 | `docs/component-taxonomy.md` §2 now has a vocabulary row for the MCP server. Should "agent-facing adapter surface" become a formal kind in the §4 decision tree, or stay a vocabulary entry? |
| Q2 | Is there an authoritative `entity.type` → owning-service mapping (e.g. `Assignment` → assignment)? Needed to validate transitions without a `service_name` argument. |
| Q3 | Issue #13 item 1 asks to validate "ownership claims". No machine-readable ownership registry exists, only prose in SERVICE.md and `docs/service-responsibilities.md`. Should one be defined (schema first) before a tool is built? |
| Q4 | Phase B identity: does the MCP server sit behind operator-gateway (which has `"*"` in every policy file) or get its own SPIFFE ID with a read-only allow-list like `debrief-service`? Note `load_service_policy` returns an empty deny-all policy for a missing file. |
| Q5 | Phase B read surface: the services expose `GET /assignments/{assignment_id}`, `GET /assignments`, `GET /tasks/{task_id}`, `GET /platforms/{platform_id}`. Which should MCP read, and how is `correlation_id` propagated on queries? |
| Q6 | Should `mission-event.schema.json` get a validator tool? Its `event_type` is free-form, and which types exist is undefined. |
| Q7 | Canonical `event_type`: the state-transition schema fixes `const "StateTransitioned"`, but Assignment/Task SERVICE.md name `AssignmentStateChanged` / `TaskStateChanged`. Which wins? |
| Q8 | Should `format` checking (uuid, date-time) be enabled in `schema_validation.py`, and would that be a #18 change? |
| Q9 | Which docs (MMA-002, standards-routing, uci-message-map) are stable enough to serve as resources while #12 (standards revision manifest) is open? |
