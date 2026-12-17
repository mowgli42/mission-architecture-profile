# MAP MCP Server — Design

**Status**: Phase A built. Phase B specified (build-ready, local mode now; production gated). Phase C specified but **GATED**.
**Gate**: issue #13 (parent #6). **Settlement record**: `docs/mcp-spec-settlement.md` (finding IDs F*, proposed contracts P*, gate criteria G*).
**Audience**: an implementer who has only this repo plus `docs/mcp-build-spec.md` (A), `docs/mcp-build-spec-phase-b.md`, `docs/mcp-build-spec-phase-c.md`.
**Rule**: everything below is grounded in repo files. Anything not in the repo is a **proposed contract (P-n)** that must be added to the repo before the dependent phase. Nothing is invented (`AGENTS.md`).

## 1. Purpose and non-goals

**Purpose.** Give AI coding agents interactive, read-only access to MAP's normative contracts and pure checks (Phase A), read access to live service state (Phase B), and — only when gated criteria hold — a narrow path to *request* state transitions (Phase C). This is the "interactive discovery, validation, and diagnostic" role in MMA-001 §5.

| In scope | Non-goals |
|---|---|
| A: repo specs, schemas, templates, state models; pure validation; reconstruction from supplied events | Owning or caching mission truth or any authoritative state |
| B: GET reads of live services; advisory preflight | Authenticating humans/agents (operator-gateway does) |
| C (gated): transition *requests* with the owning service as sole decider | Authorizing anything, or recording approvals |
| Structured, never-raising errors | Replacing the Skill (MMA-001 §5) |
| | Inventing routes, event types, headers, schemas |
| | Being the CI gate (#18) |

## 2. Placement in the component taxonomy

The MCP server is an **agent-facing adapter surface**: read-mostly presentation of contracts, plus pure functions, plus (B/C) a thin HTTP client. It matches none of the four kinds in `docs/component-taxonomy.md` §4 (steps 1–3 no; step 4 `domain_service` does not apply because it owns no authoritative data). **Q1 resolved: it stays a vocabulary entry, not a fifth kind.**

| Term | Is the MCP server it? | Why |
|---|---|---|
| OMS **Isolator** | No | Not a Mission Package boundary UoR; no format/protocol conversion toward external systems. |
| UCI **Gateway Capability** | No | Not a message processor or product disseminator. |
| SPIFFE **operator-gateway** | No | Does not authenticate callers, strip `X-Verified-Actor-*` or inject `VerifiedActorContext`. Phases B/C go *through* ingress. |
| OMS Subsystem/Adapter/Service/Platform | No | Not an OMS UoR. Never call it "gateway" or the MAP Platform Service. |

§6.1 checklist:
```markdown
- Proposed name: MAP MCP server (mcp/server.py, map_mcp/)
- Kind: none of the four (agent-facing adapter surface; vocabulary entry only)
- Authoritative data owned: none. NEVER owned: Mission/Task/Assignment/Platform state, journal, outbox, actor identity, policy
- Upstream trust boundary: A: local stdio (developer trust). B/C: MCP client over stdio; service calls via trusted ingress
- Downstream consumers: AI coding agents / MCP clients
- Correlation: A none. B `X-Correlation-ID` header per read (D2). C explicit correlation_id + causation_id on every command
- Distinct from: Isolator, UCI Gateway Capability, operator-gateway
```

## 3. Phased scope

| Phase | Scope | Status | Gate |
|---|---|---|---|
| **A** | Read-only contract discovery, pure validation, reconstruction from supplied events. No network. | **Built** (PR #21) | none |
| **B** | Read-only queries to live services (4 GET routes + advisory preflight). Tools registered only when configured. | **Specified.** *B-local* (loopback/direct) buildable now. *B-production* (via ingress with identity) needs B1–B4 | `docs/mcp-spec-settlement.md` §5 |
| **C** | Transition *requests* (no creates in v1). Disabled by default, dry-run default. | **GATED**, specified for later build | G1–G10 |

**Why C is gated.** #13 says not to expand MCP until envelope, mission-thread and progress/auth baselines are stable. Services today default correlation/causation to random UUIDs (F7), have no `command_id` (P5), authorize commands with `"*"` only (F5/F6, P6), cannot carry provenance (F10), and expose no event-read route to verify effects (P3). Commands mutate authoritative state, and only the owning service decides validity (MMA-001 Rule 1, spiffe Rule A). `mission-thread` forbids an AI recommendation becoming an authorization by acceptance alone.

Issue #13 items 2–4 (CI checks, mission-thread evidence, Skill templates) are not MCP-server scope. Item 1's "ownership claims" is deferred (Q3).

## 4. Capability catalogue — Phase A

Service keys: `assignment`, `task`, `platform` (aliases `X-service`). Every tool returns `{"ok":true,...}` or the §8 error object. Exact signatures: `docs/mcp-build-spec.md`.

### 4.1 Tools

| Tool | Input | Output (summary) | Backing |
|---|---|---|---|
| `list_services` | — | services, kind, SERVICE.md path, initial state, states | state-machine modules |
| `get_rules` | — | MMA-001 text | `docs/MMA-001-principles.md` |
| `get_service_template` | `service_name` | SERVICE.md text | `services/<name>-service/SERVICE.md` |
| `get_state_model` | `service_name` | states, initial, terminal, transitions | `TRANSITIONS`, `INITIAL_STATE` |
| `get_event_schema` | `schema_name="state-transition"` | JSON Schema | allow-listed `schemas/**` |
| `list_contracts` | — | allow-listed resource URIs | resource allow-list |
| `validate_transition` | `service_name`, `current_state`, `target_state` | `valid`, reason code, allowed targets | `TRANSITIONS` + `assert_allowed_transition` |
| `validate_envelope` | `event_json` | `valid`, `error_detail` | `event-envelope.schema.json` |
| `validate_actor` | `actor_json` | `valid`, `error_detail` | `actor-context.schema.json` |
| `validate_state_transition_event` | `event_json`, `service_name=None` | schema + optional transition check | `state-transition-event.schema.json` + `TRANSITIONS` |
| `reconstruct_entity` | `entity_id`, `events_json`, `as_of=None`, `entity_type=None` | entity, evidence, causal links | `debrief/reconstruct.py` |
| `list_service_contracts` | — | contracts with produces / consumes / endpoints, lint finding count | contracts/*/CONTRACT.md via map_contracts.lint |
| `get_service_contract` | `contract_id` (an id, data-dictionary or README) | parsed front matter + Markdown body | allow-listed contracts/** |
| `check_contract_compatibility` | `producer=None, consumer=None` | compatible, findings (rule C001–C014) | map_contracts.lint (all, or one producer → consumer pair) |
| `lint_contract_draft` | `contract_markdown` | valid, findings for the draft and for contracts it breaks | map_contracts.lint over a temp copy; repo untouched |

Known behavior (F3): service-emitted creation events carry `transition.from="NONE"`, which `validate_state_transition_event(service_name=…)` currently reports as `UNKNOWN_CURRENT_STATE`. Planned additive fix is in the settlement doc (RECOMMENDED).

### 4.2 Resources (`map://`, allow-list only)

| URI | Backing | MIME |
|---|---|---|
| `map://docs/{name}`, name ∈ `mma-001`, `mma-002`, `component-taxonomy`, `service-responsibilities`, `spiffe-identity`, `standards-routing`, `uci-message-map` | `docs/<file>` | text/markdown |
| `map://skill/map-skill` | `skills/map-skill.md` | text/markdown |
| `map://schemas/{name}`, name ∈ `event-envelope`, `actor-context`, `state-transition-event`, `mission-event`, `service-contract` | `schemas/**` | application/json |
| `map://services/{service}/service-md` | `services/<service>-service/SERVICE.md` | text/markdown |
| `map://services/{service}/state-model` | generated from `TRANSITIONS`/`INITIAL_STATE` | application/json |
| `map://openspec/{capability}` | `openspec/specs/<capability>/spec.md` | text/markdown |

Missing file → `CONTRACT_FILE_MISSING`. Q9: `standards-routing` and `uci-message-map` are described in `list_contracts` as "reference; subject to #12".

### 4.3 Prompts

`classify_component(name, description)` (taxonomy §4 tree + §6.1 checklist), `new_service_workflow(service_name)` (10-step skill workflow), `review_event_payload(event_json)` (calls validators; reports only what tools returned).

## 5. Contracts used

| Path | Use |
|---|---|
| `schemas/common/event-envelope.schema.json` | `validate_envelope` |
| `schemas/common/actor-context.schema.json` | `validate_actor` |
| `schemas/events/state-transition-event.schema.json` | `validate_state_transition_event` |
| `schemas/events/mission-event.schema.json`, `schemas/contracts/service-contract.schema.json` | resources only (Q6) |
| `services/common/schema_validation.py`, `state_machine.py` | validators, transition check |
| `*/domain/state_machine.py` | `TRANSITIONS`, `INITIAL_STATE` |
| `debrief/reconstruct.py` | `reconstruct_from_events` |
| `services/*/main.py` (as an HTTP contract only) | B/C route shapes (§14, §15). MCP never imports service `main.py` |
| `docs/spiffe-identity.md`, `policies/*.yaml`, `services/common/{identity,policy}.py` | B/C identity rules (reference; MCP does not import them) |

## 6. Authn / authz (all phases)

| Mode | Rule |
|---|---|
| **A, stdio** | Developer trust; no identity claims; no authorization decisions. MUST NOT fabricate an actor. |
| **B** | Reads go to a configured service base URL. In *loopback* mode (local reference services) there is no identity; service GETs are unauthenticated today (F5). In *gateway* mode the MCP connects to the trusted ingress, which authenticates the MCP as its own principal and injects `VerifiedActorContext`. The MCP sends **no identity headers**. The principal is a **read-only** principal, not the `"*"` operator-gateway grant (D1: `spiffe://prod.mission.example/map/mcp-reader`; P2). |
| **C (gated)** | Same ingress path with a **separate `ai_agent` principal**; services authorize by **named command operations** (P6), and the owning service decides state validity. The MCP's own env allow-list is a local safety filter, not authorization. |
| **Header forging** | MUST NOT set or forward `X-Verified-Actor-Id`/`-Kind`; enforced by a client wrapper and a grep test. |
| **Actor provenance (Rule D)** | Actor on events comes from the verified peer/gateway principal, never tool arguments or bodies. No tool accepts `actor`. |
| **Default deny** | A missing policy file is an empty deny-all policy (`load_service_policy`). |

## 7. Correlation

| Phase | Behavior |
|---|---|
| A | No events; none. |
| B | Every live read sends `X-Correlation-ID` (D2). The MCP reuses the caller's `correlation_id` argument if given, else generates a uuid4. It is logged to stderr and returned in `read.correlation_id`; services echo it on the response (P4). |
| C | Every command sends `correlation_id` and `causation_id` in the body (fields that exist today). Services default these to random UUIDs when omitted (F7), which breaks the causal chain, so the MCP always sends explicit values. Executing (`dry_run=false`) requires an explicit `causation_id` and never fabricates one. |

## 8. Error handling (Phase A; B/C add codes in §14.4, §15.4)

- Tools never raise. Tracebacks go to stderr only (stdout is the stdio channel).
- Validation *failure* is success: `{"ok":true,"valid":false}`. Errors are for bad calls.

```json
{"ok": false, "error": {"code": "UNKNOWN_SERVICE", "message": "...", "details": {"allowed": ["assignment","task","platform"]}}}
```

| Code | Trigger |
|---|---|
| `UNKNOWN_SERVICE` / `UNKNOWN_SCHEMA` / `UNKNOWN_RESOURCE` | name not allow-listed |
| `MALFORMED_JSON` | `json.loads` failed (payload not echoed) |
| `INVALID_INPUT` | wrong type, empty, bad `as_of` |
| `PAYLOAD_TOO_LARGE` | limit exceeded (1 MiB JSON, 10,000 events, 128-char names) |
| `CONTRACT_FILE_MISSING` | allow-listed file absent |
| `INTERNAL_ERROR` | unexpected; generic message |

## 9. Validation

- Schema validation reuses `build_event_schema_validator` (resolves actor `$ref`). Do not copy registry logic.
- Transition validation reuses `TRANSITIONS` and `assert_allowed_transition`. **No transition table may be duplicated** in `mcp/` or `map_mcp/`.
- `service_name` is explicit (Q2). Never inferred from `entity.type`.
- Validators report `format_checked:false` (Q8). `reconstruct_entity` passes `evidence.incomplete` through unabridged.

## 10. Security

| Concern | Control |
|---|---|
| Path traversal | Names → fixed paths from an in-code allow-list; `openspec/{capability}` must match `^[a-z0-9][a-z0-9-]*$`. |
| Secrets | Never read `.env`, `*.pem`, `*.key`, `policies/`. TLS file paths (B/C) come from env and are never logged, echoed or served. |
| Write/network | A: none. B: GET to configured base URLs only. C: POST only to the 3 transition routes, only when enabled. |
| Resource exhaustion | Size/count limits (A §8; B/C response and timeout limits). |
| SSRF | Base URLs only from env, validated at startup; tool args never contain URLs or paths. No redirects followed. |
| stdout hygiene | Only the MCP protocol on stdout. |

## 11. Testing approach

- **A**: direct pure-function tests, in-process MCP client, bootstrap subprocess test, one test per OpenSpec scenario.
- **B**: `httpx.MockTransport` for error mapping; the real service apps via `create_app(db_path=tmp, sink=JsonlFileSink(tmp))` and Starlette `TestClient` (an `httpx.Client`) injected per service. No external network; loopback sockets only if a test explicitly needs them.
- **C**: the same, plus negative tests that the safety rules hold.
- Services run `app = create_app()` at import and create `var/` under cwd (F12). Tests set the `*_SERVICE_DB`/`*_SERVICE_SINK` env first.
- Tests must not depend on `tests/conformance/test_conformance.py` (F11).

## 12. Known repo issues relevant to MCP (checked on `main` @ dc62d00)

| Issue | Evidence / status |
|---|---|
| Bootstrap, platform model | **Fixed** in Phase A (`map_mcp/`). |
| Stale conformance test | `tests/conformance/test_conformance.py` fails collection (#19 removed its imports). #18. |
| `event_type` naming | **Settled** → `StateTransitioned` (F1). SERVICE.md/spec aligned. |
| Creation events `from:"NONE"` | F3. |
| Policy shadowing of `"*"` | F6 (`is_allowed`). |
| GET routes unguarded; no event-list routes | F4, F5. |
| No `command_id`; random default correlation/causation | F7. |
| Format checking off | Q8, #18. |
| `get_event_schema` alias echo | F15. |
| SERVICE.md claims lifecycle endpoints not visible in `main.py` | F9. |
| Python version drift | `IMPLEMENTATION-README.md` 3.12 vs spec 3.13. |
| No ownership registry | Q3. |

## 13. Resolutions (was: open questions) and Decisions for Toby

| Q | Resolution | Status |
|---|---|---|
| Q1 | Vocabulary entry only. | RECOMMENDED |
| Q2 | No authoritative mapping; keep `service_name` explicit; any future inference via `producer`. | RECOMMENDED |
| Q3 | Defer ownership registry (schema first). | RECOMMENDED |
| Q4 | B: `spiffe://prod.mission.example/map/mcp-reader` (read ops only). C: `spiffe://prod.mission.example/map/mcp-agent` (`ai_agent`, named transition ops). | **DECIDED (D1)** |
| Q5 | Read set = 4 GETs. `X-Correlation-ID` header, reused or generated per call, echoed by services. | **DECIDED (D2)** |
| Q6 | No mission-event validator now; shape-only later if wanted, no event-type allow-list. | RECOMMENDED |
| Q7 | `StateTransitioned`. | SETTLED-FROM-EVIDENCE |
| Q8 | Leave off; #18 owns. | RECOMMENDED |
| Q9 | Serve stable docs; mark routing/UCI docs "subject to #12". | RECOMMENDED |

**Decisions recorded** (settlement doc §6, Toby 2026-12-16): D1 dedicated read-only identity for B, separate AI-agent identity for C; D2 `X-Correlation-ID` on reads; D3 `command_id` is a machine-generated idempotency key deduped by services; D4 Phase C v1 = transitions only. Still open: P7 approval linkage (#9).

## 14. Phase B design — live reads

### 14.1 Tools (exact signatures in `docs/mcp-build-spec-phase-b.md`)

| Tool | Upstream | Notes |
|---|---|---|
| `get_assignment(assignment_id)` | `GET /assignments/{assignment_id}` | policy op name `get_assignment` |
| `list_assignments(asset_id=None, limit=100)` | `GET /assignments[?asset_id=]` | no paging upstream → client cap (F14); no policy op exists yet (P2) |
| `get_task(task_id)` | `GET /tasks/{task_id}` | `get_task` |
| `get_platform(platform_id)` | `GET /platforms/{platform_id}` | `get_platform` |
| `preflight_transition(service_name, entity_id, target_state)` | one GET + local `TRANSITIONS` | **advisory** only; returns `current_version` for a later request |
| `get_live_config()` | none | mode, configured services, limits; no secrets, no network |

Live tools are registered **only** when `MAP_MCP_LIVE_MODE` ≠ `off` (default `off`), so the default tool list equals Phase A. There are no event-list tools until P3 exists.

### 14.2 Identity / authn / authz path
`MCP client → map_mcp (stdio) → [ingress: authenticates MCP principal, injects VerifiedActorContext] → service GET → policy op get_*`. Today (reference code) the service GETs perform no check; production-readiness criteria B1–B4 in the settlement doc close that. In loopback mode the MCP connects straight to the reference service.

### 14.3 Read-only enforcement
The HTTP wrapper allows method `GET` only, rejects any header name starting `x-verified-actor`, builds paths only from fixed templates with `quote(id, safe="")`, and never follows redirects. Tests assert each of these, and a grep test asserts the string `X-Verified-Actor` is absent from `map_mcp/`.

### 14.4 Error mapping from HTTP

| Upstream | MCP code |
|---|---|
| 200 + valid shape | success |
| 200 non-JSON / missing `<id>`,`status`,`version` / id mismatch / not an object | `UPSTREAM_BAD_RESPONSE` |
| 404 | `NOT_FOUND` |
| 401 | `UPSTREAM_UNAUTHENTICATED` |
| 403 | `UPSTREAM_FORBIDDEN` |
| 422 | `UPSTREAM_ERROR` (details.status only) |
| other 4xx / 5xx | `UPSTREAM_ERROR` |
| connect error / DNS | `UPSTREAM_UNAVAILABLE` |
| timeout | `UPSTREAM_TIMEOUT` |
| body > 1 MiB | `RESPONSE_TOO_LARGE` |
| service not configured | `UPSTREAM_NOT_CONFIGURED` |

Details carry `service`, `status`, `mcp_request_id` — never upstream body text or headers.

### 14.5 Provenance and freshness
Every success includes `read.{upstream, route, retrieved_at, mcp_request_id, consistency:"point_in_time_read"}`. The record is the owning service's answer at that instant; the MCP asserts nothing more and caches nothing.

## 15. Phase C design — commands (GATED)

### 15.1 Tools (exact signatures in `docs/mcp-build-spec-phase-c.md`)

| Tool | Upstream |
|---|---|
| `request_transition(service_name, entity_id, to_state, expected_version, reason, command_id, correlation_id=None, causation_id=None, dry_run=True)` | `POST /assignments/{id}/transitions`, `POST /tasks/{id}/transitions`, `POST /platforms/{id}/transitions` |

Registered only when `MAP_MCP_COMMANDS_ENABLED=true` **and** Phase B is configured. v1 has **no create tools**. The tool name says "request": the MCP requests; the owning service decides.

### 15.2 Authorization path
`request → local filter (MAP_MCP_COMMAND_ALLOW "service:to_state") → advisory preflight → ingress (MCP's ai_agent principal) → service policy named op (P6) → service state machine + expected_version`. Only the last two authorize. A local-filter pass is never reported as authorization.

### 15.3 Idempotency, conflicts, retries
- `command_id` (D3) is a uuid4 idempotency key: caller-supplied or MCP-generated, never typed by a person, always returned. It is sent once P5 exists; the service then returns the original result on replay.
- `expected_version` is **required** (no default, no "force"). Optimistic concurrency is enforced by the service.
- **Never auto-retry a POST.** Timeout/connection loss after send → `OUTCOME_UNKNOWN`, with instruction to `get_*` and compare `version` and `status`. A retry of an applied transition without P5 returns 409.
- Stale preflight (`expected_version` ≠ current) → `CONFLICT_VERSION` with no POST.

### 15.4 Error mapping

| Upstream | MCP code |
|---|---|
| 200 | success (`executed:true`, upstream body verbatim) |
| 401/403 | `UPSTREAM_UNAUTHENTICATED` / `UPSTREAM_FORBIDDEN` |
| 404 | `NOT_FOUND` |
| 409 on transition route | `CONFLICT_VERSION` (+ best-effort `details.current` from a GET) |
| 422, string detail | `TRANSITION_REJECTED` |
| 422, list detail | `UPSTREAM_VALIDATION` |
| timeout / reset / 5xx after send | `OUTCOME_UNKNOWN` |
| local allow-list miss | `COMMAND_NOT_PERMITTED` |
| disabled | tool not registered |

### 15.5 Provenance — AI never becomes authorization
- The MCP issues *requests* only. Events record the verified actor (`actor.kind` = `ai_agent`), so AI-initiated changes are distinguishable today (F10).
- The MCP sets **no** `provenance` and has no `actor` argument. P8 constrains provenance to the envelope enum.
- There is **no** approve/authorize/consent/record-decision tool. A human determination is a separate event with `fact_kind=human_approved_determination`, produced by its own authorized path (P7, #9). Acceptance of a request never counts as approval.
- Responses state `"authorization":"decided_by_owning_service"` and never say "approved".

### 15.6 Never exposed
Actor/identity arguments or headers; raw HTTP or arbitrary URL/path passthrough; `force`/skip-version; batch commands; create/delete; outbox, journal or policy access; replay/redispatch; choosing base URL; setting provenance; approval tools.

### 15.7 Read-only enforcement for the rest
Phase A/B tools stay read-only regardless of the C flag. The HTTP wrapper permits POST only via `request_transition`'s internal call to the fixed transition templates.
