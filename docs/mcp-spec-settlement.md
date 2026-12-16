# MCP Spec Settlement Record

**Basis**: `main @ dc62d00`, repo files only. **Scope**: OpenSpec specs, `docs/mcp-*.md`, SERVICE.md files, schemas, MMA-001/002, policies, service code, `map_mcp/`.
**Status values**: SETTLED-FROM-EVIDENCE · RECOMMENDED · DECISION FOR TOBY.
**Rule**: nothing here invents routes, event types, headers or schemas. Anything missing is a **proposed contract (P-n)** that must be added to the repo first.

## 1. Findings

| ID | Refs | Inconsistency / gap | Resolution | Status |
|---|---|---|---|---|
| F1 | `state-transition-event.schema.json` (`const StateTransitioned`); 3× `main.py::_build_event`; platform SERVICE.md vs assignment/task SERVICE.md, `assignment-lifecycle/spec.md`, `component-taxonomy.md` §6.3 template (`AssignmentStateChanged` / `TaskStateChanged` / `PlatformStateChanged`) | Two event names for one event class | `StateTransitioned` is canonical. Entity is identified by `entity.type` ∈ `Assignment`/`Task`/`Platform`. Aligned the 4 files (§4). | SETTLED-FROM-EVIDENCE |
| F2 | `mission-event.schema.json` (free-form `event_type`; examples MissionCreated/MissionStarted), `mission-lifecycle/spec.md` (MissionCreated, MissionPlanned) | Looks like a naming conflict, but is a different event class. No mission service or route exists. | No conflict. MCP makes no mission-state claims. Schema served as a resource only. | SETTLED-FROM-EVIDENCE |
| F3 | all `main.py` create paths (`from_state="NONE"`); `TRANSITIONS`; `map_mcp/tools.py::validate_state_transition_event` | Creation events use sentinel `transition.from="NONE"`. It is in no schema, spec or `TRANSITIONS`, so Phase A with `service_name` reports `UNKNOWN_CURRENT_STATE` for real service-emitted creation events. Verified by calling it. | Documented the sentinel in `openspec/specs/state-transitions/spec.md` (as emitted). Follow-up: additive MCP rule `from=="NONE"` and `to==INITIAL_STATE` → creation transition (code change, not in this PR). | SETTLED-FROM-EVIDENCE (documented) |
| F4 | `policies/*.yaml` vs routes | Policies grant debrief `list_assignment_events`/`list_task_events`; **no such routes exist**. SERVICE.md admits history lives in the outbox. | Event-list queries are proposed contract **P3**. Phase B has no event reads. | SETTLED-FROM-EVIDENCE |
| F5 | GET routes in 3× `main.py` | The 4 GET routes have no actor dependency. Only POSTs enforce `require_authorized_actor(policy,"*")`. The named read operations in policies are **unenforced**. | Reads are unauthenticated at the service in reference code. Phase B production mode needs **P2**. | SETTLED-FROM-EVIDENCE |
| F6 | `services/common/policy.py::is_allowed` | `allowed = ops.get(operation) or ops.get("*")`: a named op set **shadows** `"*"`. Verified on `policies/task-service.yaml`: `is_allowed("get_task", operator-gateway)` is **False**, while `is_allowed("*", …)` is True for it. Checking `get_assignment` would 403 `operator-gateway` (its `"*"` is never consulted) and allow only debrief. The first `"*"` test checks for a literal actor id `"*"`. | Fix before guarding any GET with a named op (**P1**). Blocks Phase B production mode and Phase C. | SETTLED-FROM-EVIDENCE |
| F7 | SERVICE.md "Commands" vs request models | SERVICE.md says every command has `command_id`, reason code, timestamp. Code has none of `command_id` or `reason_code` (only `reason`). `correlation_id`/`causation_id` **default to random UUIDs**, so an omitted causation_id breaks the chain. | `command_id` + dedupe is **P5**. MCP must always send explicit correlation/causation on commands. | SETTLED-FROM-EVIDENCE |
| F8 | assignment/task SERVICE.md "Authoritative data" vs models | SERVICE.md lists mission, assignee, role. Code stores `task_id`+`asset_id` (assignment) and `title` (task). Records expose `status`, not `state`. | MCP returns upstream records verbatim and assumes only `<id>`, `status`, `version`. Field model is #8's. | RECOMMENDED |
| F9 | SERVICE.md "Lifecycle" | Claims `/health`, `/readiness`, `/status`, `/capabilities`, `/dependencies`, `/version`, `/metrics`. Verified with TestClient on the task service: all return 404; only `/health/outbox` (from `services/common/fastapi_integration.py`) returns 200. | Phase B does not depend on them. Fix SERVICE.md or add the endpoints (not in this PR). | SETTLED-FROM-EVIDENCE (gap recorded) |
| F10 | `event-envelope` (provenance enum) vs `state-transition-event` (`provenance`: free object); services emit no provenance; request models cannot carry it | AI-vs-human distinction is not schema-enforced on transition events. Today it is distinguishable only via `actor.kind` (`ai_agent` is in the actor enum). | Phase C gate (**P8**). MCP never sets provenance. | SETTLED-FROM-EVIDENCE |
| F11 | `tests/conformance/test_conformance.py` | Fails collection (imports modules removed in #19). | List only; owned by #18. MCP tests must not depend on it. | SETTLED-FROM-EVIDENCE |
| F12 | all `main.py` (`app = create_app()` at import) | Importing a service module creates `var/db` and `var/sinks` under cwd. | Tests set `*_SERVICE_DB`/`*_SERVICE_SINK` env (or chdir to tmp) before first import. | SETTLED-FROM-EVIDENCE |
| F13 | `main.py` HTTP errors | 409 means "already exists" on create routes and "version conflict" on transition routes. 422 is either a state-machine rejection (string detail) or FastAPI validation (list detail). 401 = no actor, 403 = policy. | Mapping is per route and per detail type, never by parsing text. See Phase B/C specs. | SETTLED-FROM-EVIDENCE |
| F14 | `GET /assignments` | Unbounded, no paging. | MCP caps client-side (`limit`, byte cap, `truncated`). | SETTLED-FROM-EVIDENCE |
| F15 | `map_mcp/tools.py::get_event_schema` vs `mcp-build-spec.md` §6 #5 | Spec shows the resolved name `state-transition-event`. Code echoes the alias `state-transition`. | Fix code to resolve the alias (small follow-up), or relax the spec. Not changed here. | RECOMMENDED |
| F16 | `docs/spiffe-identity.md` | Omits platform-service ID/policy. Says operator-gateway gets "All commands" while policy `"*"` also covers reads. | Doc follow-up. Not needed for MCP. | RECOMMENDED |
| F17 | `AGENTS.md` | "MCP: read-only Phase A only". It would make an agent refuse Phase B. | Updated: Phase A read-only as built; Phase B only per `docs/mcp-build-spec-phase-b.md` (opt-in, GET-only); Phase C not until G1–G10. | SETTLED-FROM-EVIDENCE |
| F18 | `docs/mcp-server.md` §12 | Stale (platform model and bootstrap are now fixed; cites old commit). | Rewritten in the updated doc. | SETTLED-FROM-EVIDENCE |

## 2. Q1–Q9 resolutions

| Q | Resolution | Basis | Status |
|---|---|---|---|
| Q1 | Stay a **vocabulary entry**, not a fifth kind. | The taxonomy tree has four kinds. The MCP server owns no authoritative data, and MMA-001 §5 makes it an adjunct. | RECOMMENDED |
| Q2 | No authoritative `entity.type`→service mapping. De facto in code: `Assignment`/`Task`/`Platform`, with `producer` = `<x>-service`. Keep `service_name` explicit. Any future inference uses `producer`, never `entity.type`, and must report mismatch. | `main.py` emitters; envelope `producer` description | RECOMMENDED |
| Q3 | Defer an ownership registry. Schema first. Not needed for B or C. | No machine-readable registry exists | RECOMMENDED |
| Q4 | Phase B: MCP never self-asserts identity. It reaches services via the trusted ingress (operator-gateway) as a **dedicated read-only principal**, not via `"*"`. Phase C: a **separate** `ai_agent` principal with named command ops. Principal names and policy entries do not exist, so they are proposed (**P6**). Local/loopback mode needs none. | spiffe Rules A–D; policies; F5–F6 | **DECISION FOR TOBY** |
| Q5 | Read set = the 4 GETs (`GET /assignments/{assignment_id}`, `GET /assignments`, `GET /tasks/{task_id}`, `GET /platforms/{platform_id}`). Correlation: **no header/param is defined for queries**. Phase B generates a local `mcp_request_id` (returned, logged to stderr, not sent). Sending a correlation id upstream needs **P4**. | F5, F13; routes | Route set SETTLED-FROM-EVIDENCE; header DECISION FOR TOBY |
| Q6 | No `mission-event` validator now. `validate_envelope` already covers shared fields (envelope has `additionalProperties:true`). If wanted later, add a shape-only `validate_mission_event` with **no event-type allow-list**. Not a gate. | F2 | RECOMMENDED |
| Q7 | `StateTransitioned`. | F1 | SETTLED-FROM-EVIDENCE |
| Q8 | Leave `format` checking off in MCP (`format_checked:false` stays). Enabling it is a `services/common` change owned by #18, to be tested against emitted events first. | `build_event_schema_validator` has no `format_checker` | RECOMMENDED |
| Q9 | Keep MMA-001/002, taxonomy, service-responsibilities and spiffe served (all normative or in-repo stable). Keep `standards-routing` and `uci-message-map` served, but describe them in `list_contracts` as "reference; subject to #12". Content was not available for review here. | MMA-002 header; #12 open | RECOMMENDED |

## 3. Proposed contracts that must exist before the dependent phase

| ID | Contract (names to be fixed by the owner) | Needed by |
|---|---|---|
| P1 | `policy.py`: a named operation falls back to `"*"` grants. Tests: gateway allowed on `get_assignment`, debrief denied on commands. | B-prod, C |
| P2 | GET routes depend on `require_authorized_actor(policy, "<named read op>")`. A policy op for `GET /assignments` (no name exists today). Policy entry for the MCP read principal. | B-prod |
| P3 | Event-list query routes backing `list_assignment_events`/`list_task_events` (platform has no policy op). Paths not defined in the repo. | C (verify effects/approvals) |
| P4 | A correlation header or parameter on queries. | B (optional) |
| P5 | `command_id` on command bodies plus service-side dedupe returning the original result on replay. | C |
| P6 | Named command ops in policies (replace `"*"` for MCP), proposed: `transition_assignment`, `transition_task`, `transition_platform`. A distinct `ai_agent` principal. | C |
| P7 | Authorization linkage: how a human approval event is referenced by a command (#9). | C |
| P8 | State-transition `provenance` constrained to the envelope enum; the stamping rule for actor kind `ai_agent` defined. | C |

## 4. Alignment edits applied (evidence-only)

`services/assignment-service/SERVICE.md`, `services/task-service/SERVICE.md`, `openspec/specs/assignment-lifecycle/spec.md`, `docs/component-taxonomy.md` (§6.3 template): event name → `StateTransitioned`. `openspec/specs/state-transitions/spec.md`: creation sentinel documented. `AGENTS.md`: MCP rule covers Phase B (specified) and Phase C (gated). No schema or code changes.

## 5. Phase gates

**Phase B-local** (loopback/direct to reference services, reads unauthenticated as the code is today): **buildable now**. No criteria beyond the Phase B spec.

**Phase B-production** (gateway mode) — all must be true:
- B1: Q4 decided and the MCP read principal is in `policies/*.yaml` (P6).
- B2: P1 merged, with a test showing the gateway allowed and an unlisted id denied for `get_*`.
- B3: the 3 GET routes use named ops (P2); a test shows 401 without actor and 403 for an unlisted actor.
- B4: Toby decides P4 (adopt, or record "local-only correlation").

**Phase C gate** — Phase C is **GATED**. Build only when **all** hold; each is checkable:

| Gate | Sibling | Criterion (checkable) |
|---|---|---|
| G1 | #13 | Maintainer comment/label lifting "do not expand MCP" is on #13. |
| G2 | #9 | OpenSpec capability defines recommend / request / authorize. `policies/*.yaml` have named command ops for an `ai_agent` principal (no `"*"` for it). Command routes use named ops. Test: that principal is 403 on an unlisted op (P1, P6, P7). |
| G3 | #10 | Outbox baseline spec merged (delivery, dedupe, dead-letter). The conformance test for it passes. |
| G4 | #16 | Event-list routes exist (P3), documented in SERVICE.md, and tested to return journaled events including the command's `event_id`. |
| G5 | #13 envelope | `command_id` accepted and deduped (P5): a replay returns the original result with no second event (test). Provenance rule P8 is merged and tested. |
| G6 | #8 | SERVICE.md "Authoritative data" matches the request/response models (resolves F8). |
| G7 | #7 | Progress model merged, or an explicit note on #13 scopes Phase C to entity transitions only. |
| G8 | #12 | Manifest merged, or note that transition-only Phase C does not cite standards (Q9). |
| G9 | #18 | CI runs `pytest tests/` with zero collection errors (F11 fixed) and includes `tests/mcp_server`. CI test: no `TRANSITIONS` copies in `map_mcp/`; no `X-Verified-Actor` in `map_mcp/`; command tools are absent when disabled. |
| G10 | Phase B | Phase B acceptance checklist complete, and B-production criteria met. |

## 6. Decisions for Toby

1. **Q4/P6**: names of the MCP read principal and the `ai_agent` principal. Whether the MCP is behind the gateway or a separate ID.
2. **P4**: header/param name for query correlation, or accept local-only.
3. **P5/P7**: who implements `command_id` and the approval linkage (suggest under #9/#10).
4. **Scope**: Phase C v1 = transitions only (recommended); creates deferred.
5. Update `AGENTS.md` MCP rule again when Phase B code merges (it now says Phase B is specified, not built).
