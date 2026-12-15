# MAP Component Taxonomy — Sensor Interfaces, Platform Services, Gateways

**Audience**: AI coding agents (and humans) who do **not** already know OMS or AMS-GRA.  
**Status**: Teaching / prototype (graham-bell). Not a substitute for MMA-001 rules.  
**Related**: `docs/MMA-001-principles.md`, `docs/service-responsibilities.md`, `docs/spiffe-identity.md`, `skills/map-skill.md`

## 1. Why this document exists

MAP tells agents how to build **operable** services (ownership, state, events, reconstruction).  
OMS / UCI / AMS-GRA tell systems how to **interoperate**.

Agents that only see MAP’s flat service list often invent the wrong boundary:

| Trap | Wrong outcome |
|------|----------------|
| Treat every name as a peer FastAPI domain service | Sensor adapters “own” mission assignment truth |
| Equate MAP “Platform Service” with OMS “platform services” | Confused ownership and duplicate state |
| Treat every “gateway” as the SPIFFE operator ingress | Foreign systems write into authoritative MAP state |

**Rule**: Before scaffolding code, classify the component kind. Anatomy follows kind.

## 2. MAP vs OMS / AMS-GRA (minimum vocabulary)

| Term | What it means here | What it is **not** |
|------|--------------------|--------------------|
| **OMS / UCI** | Interoperability contracts: how components exchange messages and capabilities across a mission system | MAP’s implementation rules |
| **AMS GRA** | Ground/reference architecture patterns for how ground applications and services relate | A MAP service name |
| **MAP** | How to implement a capability so it is owned, stateful, auditable, and reconstructable | A wire protocol standard |
| **Operator gateway** (`docs/spiffe-identity.md`) | Identity/auth ingress for humans and AI agents into MAP services | A bridge to another aircraft, C2, or OMS peer |

House vocabulary (also in `AGENTS.md`): write **MAP**, not “OMS”, when meaning this profile. Do not treat MAP and OMS as synonyms.

## 3. Three component kinds

```text
                    ┌─────────────────────────────┐
                    │   Foreign system / peer     │
                    │  (other platform, C2, OMS)  │
                    └──────────────▲──────────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    │  3. SYSTEM GATEWAY          │
                    │  translate + quarantine     │
                    │  do NOT own foreign state   │
                    └──────────────▲──────────────┘
                                   │
         ┌─────────────────────────┼─────────────────────────┐
         │                         │                         │
┌────────┴────────┐     ┌──────────┴──────────┐    ┌─────────┴─────────┐
│ 2. PLATFORM     │     │  DOMAIN SERVICES    │    │ 1. SENSOR /       │
│    DOMAIN       │◄────┤  Mission, Task,     │───►│    DEVICE         │
│    SERVICE      │     │  Assignment, …      │    │    INTERFACE      │
│  owns *this*    │     │  own mission truth  │    │  adapt device     │
│  platform state │     └─────────────────────┘    │  do NOT own       │
└─────────────────┘                                │  mission truth    │
                                                   └─────────▲─────────┘
                                                             │
                                                   ┌─────────┴─────────┐
                                                   │  Physical / sim   │
                                                   │  sensor / effector│
                                                   └───────────────────┘
```

### 3.1 Sensor / device interface (adapter)

**Job**: Speak to a sensor or effector; translate between device/protocol space and MAP contracts; report link health and data freshness.

| Owns | Does **not** own |
|------|------------------|
| Device session / link state | Mission lifecycle |
| Sensor configuration *as applied to the device* | Assignment / task authoritative state |
| Raw or near-raw observation ingress shaping | Platform availability for the whole aircraft |
| Freshness of *this* sensor feed | Foreign system identity mapping |

**Typical MAP events**: `SensorLinkStateChanged`, `SensorConfigApplied`, `ObservationIngested` (when productized).  
**Trust boundary**: device and its driver; treat device data as untrusted until validated.

### 3.2 Platform domain service

**Job**: Authoritative owner of **this system’s** platform entity: identity, availability, capability offers, status, freshness of platform-level truth.

| Owns | Does **not** own |
|------|------------------|
| `platform_id` and platform state machine | Sensor device drivers |
| Availability / assignment eligibility of the platform | Tasks and missions |
| Platform-level capability summary (what this platform offers) | Foreign platforms’ authoritative state |
| Freshness of platform status | Operator identity ingress |

**Name collision warning**: In MAP, “Platform Service” means a **domain service about the platform entity**. It is **not** shorthand for “every OMS platform service” or “the vehicle middleware.”

**Reference in this repo**: `services/platform-service/` — availability scaffold only.

### 3.3 System gateway (cross-platform / cross-system)

**Job**: Bridge to **another** platform, C2 node, AMS GRA application, or external OMS peer. Map foreign IDs, quarantine foreign trust, translate events/commands **without becoming the owner of foreign authoritative state**.

| Owns | Does **not** own |
|------|------------------|
| Translation / mapping tables (local ↔ foreign IDs) | The foreign system’s mission/platform truth |
| Gateway session / link health to the peer | Local Assignment/Task authoritative mutations *on behalf of* unverified foreign claims |
| Ingress/egress policy for foreign messages | Operator/AI authentication (that is **operator-gateway**) |
| Provenance tags (“came from peer X”) | Silent overwrite of local journal facts |

**Distinct from operator-gateway**:  
- **Operator gateway** = humans/AI agents enter MAP with verified identity.  
- **System gateway** = another *system* peers with MAP across a trust and schema boundary.

## 4. Decision tree (AI agents: run this first)

Answer in order; stop at the first yes.

1. **Does this component primarily talk to a device, sensor, or effector protocol?**  
   → Kind = **sensor / device interface**.
2. **Does this component primarily own the lifecycle/status of *this* vehicle/platform entity for mission management?**  
   → Kind = **platform domain service**.
3. **Does this component primarily translate to/from another system, platform, or external standard peer (OMS/UCI/AMS GRA/C2)?**  
   → Kind = **system gateway**.
4. **Otherwise** → Kind = **ordinary MAP domain service** (Mission, Task, Assignment, Track, Debrief, …). Follow MMA-001 anatomy as today.

If two answers feel true, you have **two components**, not one.

## 5. Worked examples

### Example A — EO/IR turret on an aircraft

| Piece | Kind | Why |
|-------|------|-----|
| Driver that points the turret and reads frames | Sensor / device interface | Device protocol + link health |
| Service that says “Aircraft A is AVAILABLE / ASSIGNED” | Platform domain service | Owns this platform’s mission-facing status |
| Bridge that publishes selected tracks to a partner C2 over their schema | System gateway | Foreign trust + ID mapping; does not own C2’s state |
| Service that assigns Aircraft A to Mission 12 | Assignment (domain) | Owns assignment relationships |

**Anti-pattern**: One “SensorService” that also flips platform availability and accepts C2 tasking commands.

### Example B — Ground station talking to a fleet

| Piece | Kind | Why |
|-------|------|-----|
| Radio/modem adapter for vehicle telemetry | Sensor / device interface (or transport adapter) | Link + framing |
| Fleet “platform registry” for owned vehicles | Platform domain service (or fleet variant) | Authoritative for *managed* platforms |
| AMS GRA–facing connector into enterprise C2 | System gateway | External architecture boundary |
| Mission planning API | Mission domain service | Owns mission aggregate |

### Example C — What *not* to do with “gateway”

| Name | Correct kind | Wrong use |
|------|--------------|-----------|
| `operator-gateway` | Identity ingress | Using it as the only place that understands OMS messages |
| `oms-peer-gateway` | System gateway | Letting it `UPDATE` local `assignment` rows because “the peer said so” |
| `sensor-gateway` (ambiguous) | Prefer **sensor interface** if device-facing | Hiding a system gateway behind a sensor name |

## 6. Templates for other AIs

Copy these into a new `SERVICE.md` (or design note) **before** writing code. Fill every `{{placeholder}}`. Do not invent HTTP routes or event type names that are not already in `schemas/` / OpenSpec—propose contract updates first (`AGENTS.md`).

### 6.1 Classification checklist (required)

```markdown
# Component classification

- Proposed name: {{name}}
- Kind (pick one): sensor_interface | platform_domain_service | system_gateway | domain_service
- Decision-tree step that matched: {{1-4}}
- Authoritative data this component owns: {{list}}
- Authoritative data this component must NEVER own: {{list}}
- Upstream trust boundary: {{device | local services | foreign system | operator}}
- Downstream consumers: {{list}}
- Correlation: how `correlation_id` / `causation_id` enter this component: {{describe}}
- Distinct from nearby kinds: {{one sentence each}}
```

### 6.2 Sensor / device interface — `SERVICE.md` template

```markdown
# {{SensorOrDevice}} Interface

## Kind
sensor_interface

## Responsibility
Adapt {{device}} between {{protocol_or_bus}} and MAP contracts. Own link/session
state and applied device configuration. Do not own mission, assignment, or
platform availability truth.

## Authoritative data
- `{{device_id}}`
- link_state (e.g. DISCONNECTED | CONNECTING | READY | DEGRADED | FAILED)
- applied_config_version
- feed_freshness (timestamp / quality)

## Non-goals
- Mission / task / assignment commands
- Declaring the whole platform AVAILABLE/UNAVAILABLE (that is platform domain)
- Peering with foreign C2/OMS systems (that is system gateway)

## Commands (local / trusted callers only)
- `Apply{{Sensor}}Config` — …
- `Reset{{Sensor}}Link` — …

## Queries
- `Get{{Sensor}}Status`
- `Get{{Sensor}}Config`

## Events (must be journalable when they affect operations)
- `{{Sensor}}LinkStateChanged` — envelope fields per state-transition-event schema
- (Optional) observation/product events — only after schema exists in `schemas/`

## State machine
DISCONNECTED -> CONNECTING -> READY
READY -> DEGRADED -> READY | FAILED
* -> DISCONNECTED (on intentional teardown)

## Trust and validation
- Treat device bytes as untrusted until validated against {{schema_or_checks}}.
- Actor identity from VerifiedActorContext / SPIFFE — never from device payload.

## Observability
health, readiness, status, capabilities, dependencies, version, metrics.
Distinguish: process health ≠ device link state ≠ data freshness.
```

### 6.3 Platform domain service — `SERVICE.md` template

```markdown
# Platform Service (domain)

## Kind
platform_domain_service

## Responsibility
Own authoritative state for **this system's** platform entity
`{{platform_id}}`: availability, status, and capability summary used by mission
management. Not a device driver. Not an OMS peer bridge.

## Authoritative data
- `platform_id`
- platform state (see state machine)
- capability_summary (what this platform offers to planners)
- status_freshness

## Non-goals
- Sensor/effector protocols
- Foreign platform truth (ingest via system gateway as *claims*, then map)
- Operator authentication (operator-gateway)

## Commands
- `TransitionPlatform` — validated against state machine; atomic with outbox event

## Queries
- `GetPlatform`
- `ListPlatformEvents`

## Events
- `PlatformStateChanged` (or repo schema name) conforming to
  `schemas/events/state-transition-event.schema.json`

## State machine
AVAILABLE -> ASSIGNED, UNAVAILABLE
ASSIGNED -> AVAILABLE, UNAVAILABLE
UNAVAILABLE -> AVAILABLE

## Notes for AIs
If you need OMS-style “platform services” as interoperability endpoints, that is
an **external contract** concern. Implement MAP ownership here; put wire
adaptation in a **system gateway** or standards adapter, not inside this owner.
```

### 6.4 System gateway — `SERVICE.md` template

```markdown
# {{Peer}} System Gateway

## Kind
system_gateway

## Responsibility
Bridge MAP to {{peer_system}} (e.g. partner C2, AMS GRA app, OMS peer).
Translate schemas and IDs. Quarantine foreign trust. Never become the
authoritative owner of foreign—or local—domain state.

## Authoritative data (gateway-local only)
- `peer_link_id` / session state
- id_map: local_id ↔ foreign_id
- last_ingress_at / last_egress_at
- quarantine / reject reasons for bad foreign messages

## Non-goals
- Owning Mission / Task / Assignment / Platform rows
- Silently accepting foreign “commands” as local state without the owning service
- Replacing operator-gateway for human/AI identity

## Ingress path (foreign → MAP)
1. Authenticate peer (mTLS / SPIFFE / agreed peer auth).
2. Validate foreign payload against {{foreign_schema}}.
3. Map foreign IDs → local IDs (unknown IDs → reject or hold).
4. Emit a **command request** or **claim event** to the owning MAP service —
   owning service decides validity.
5. Journal gateway decisions (accepted translation vs rejected) with correlation IDs.

## Egress path (MAP → foreign)
1. Subscribe to allowed local events only.
2. Map local → foreign IDs and schemas.
3. Send; record delivery/failure without rewriting local history.

## Events (gateway)
- `PeerLinkStateChanged`
- `ForeignMessageRejected` (reason_code required)
- `IdMappingUpserted` (if mapping changes are operationally meaningful)

## Policy sketch
| Caller | May |
|--------|-----|
| Verified peer | Deliver ingress to gateway only |
| Gateway | Call owning services' **command/query** APIs per allow-list |
| Gateway | MUST NOT write other services' DBs directly |
```

### 6.5 Ordinary domain service reminder

For Mission / Task / Assignment / Track / Debrief, use the existing anatomy in `docs/MMA-001-principles.md` §4 and the Assignment/Task `SERVICE.md` examples. Still fill §6.1 so you do not accidentally build a gateway or adapter in disguise.

### 6.6 Minimal contract stub (propose before coding)

When schemas do not yet exist, open a design stub—do not invent production routes:

```markdown
# Contract proposal: {{name}}

## Kind
{{sensor_interface | platform_domain_service | system_gateway | domain_service}}

## Commands (intent)
| Name | Issued by | Accepted by | Preconditions | Resulting event |
|------|-----------|-------------|---------------|-----------------|

## Queries
| Name | Returns | Freshness notes |
|------|---------|-----------------|

## Events
| Name | Payload fields | Schema status |
|------|----------------|---------------|
| … | … | proposed → add under schemas/ after review |

## OpenSpec scenarios to add
- GIVEN … WHEN … THEN …
```

## 7. Skill hook (what AIs must do)

Before implementing any new capability:

1. Complete **§6.1 Classification checklist**.
2. Copy the matching **§6.2 / §6.3 / §6.4** template into `services/{{name}}/SERVICE.md` (or a design note if not scaffolding yet).
3. If commands/events are new: update `schemas/` and OpenSpec **first** (`AGENTS.md`).
4. Apply MMA-001 rules (ownership, state machine, outbox, correlation, health).
5. Keep **operator-gateway** and **system gateway** as separate concepts in SPIFFE/policy docs.

## 8. Relationship to the illustrative service table

`docs/service-responsibilities.md` lists domain-oriented names (including Platform and Sensor). Read them through this taxonomy:

| Table row | Default kind |
|-----------|--------------|
| Platform Service | platform_domain_service |
| Sensor Service | often **sensor_interface** (or a thin domain façade *plus* an interface—prefer two components) |
| Mission / Assignment / Task / … | domain_service |
| (missing today) System / OMS / C2 bridge | system_gateway — add explicitly when needed |
| operator-gateway | identity ingress — **not** a row in the domain table |

## 9. Honesty beads (prototype limits)

- This doc teaches boundaries; it does not yet ship reference sensor-interface or system-gateway code.
- `services/platform-service/` remains a minimal availability scaffold for conformance demos.
- External OMS/UCI/AMS GRA message catalogs are **out of scope** here; gateways adapt to them without copying those standards into MAP schemas wholesale.
