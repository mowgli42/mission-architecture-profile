# MAP Component Taxonomy — Aligned to OMS / UCI / AMS GRA

**Audience**: AI coding agents (and humans) who do **not** already know OMS or AMS GRA.  
**Status**: Teaching / prototype (graham-bell). Not a substitute for MMA-001 rules.  
**Standards checked against**: OMS Standard v2.5 (OMSC-STD-001 Rev M); UCI message concepts (GatewayCapability family); AMS GRA public summary (onboard mission-system GRA).  
**Related**: `docs/MMA-001-principles.md`, `docs/service-responsibilities.md`, `docs/spiffe-identity.md`, `skills/map-skill.md`

## 1. Why this document exists

MAP tells agents how to build **operable** services (ownership, state, events, reconstruction).  
OMS / UCI / AMS GRA tell systems how to **interoperate on (and across) a mission package**.

Agents that only see MAP’s flat service list often invent the wrong boundary:

| Trap | Wrong outcome |
|------|----------------|
| Treat every name as a peer FastAPI domain service | Sensor adapters “own” mission assignment truth |
| Equate MAP “Platform Service” with OMS **Platform** | Confused ownership; OMS Platform does not provide Capabilities |
| Call every boundary a “gateway” | Miss OMS **Isolator**; conflate with UCI **Gateway Capability** |
| Treat AMS GRA as a ground architecture | Misplace onboard MFA/MFP/MPS concepts onto ground C2 |

**Rule**: Before scaffolding code, classify the component kind. Anatomy follows kind. Prefer OMS architecture terms when talking about Mission Package boundaries.

## 2. MAP vs OMS / UCI / AMS GRA (minimum vocabulary)

| Term | Source meaning | What it is **not** |
|------|----------------|--------------------|
| **OMS** | Open Mission Systems — Mission Package of Platform + Subsystems + Services + **Isolators**, exchanging via ASB/CAL | MAP’s implementation/observability rules |
| **UCI** | Message/data model (XSD) used as the OMS Message Set | The architecture element taxonomy |
| **AMS GRA** | **Onboard** Agile Mission Suite Government Reference Architecture (MFA / MFP / MPS layers; inherits OMS ASB/messages) | A ground-station or enterprise-C2 specification |
| **OMS Platform** | Infrastructure UoR: ASB, CAL, OCE/Other Mission Processing, time/position, storage. **Does not provide Capabilities** | MAP’s Platform *domain service* (entity availability owner) |
| **OMS Subsystem** | Hardware + software UoR — payloads/sensors (RADAR, EO/IR, …); may include an **Adapter** to legacy gear | A pure software Isolator |
| **OMS Service** | Software-only UoR providing mission functions/Capabilities over CAL | Identity ingress |
| **OMS Isolator** | Software UoR between the Mission Package and **external** elements; format/protocol/policy conversion; prevents cross-coupling | UCI “Gateway Capability” (see below) |
| **UCI Gateway Capability** | Schema capability: message processor / product disseminator (`GatewayCapability`, `GatewayCommand`, `GatewayActivity`, …) | The Isolator *architecture element* |
| **MAP** | How to implement a capability so it is owned, stateful, auditable, reconstructable | A wire protocol or Mission Package UoR catalog |
| **Operator gateway** (`docs/spiffe-identity.md`) | MAP identity/auth ingress for humans and AI agents | Isolator; UCI Gateway Capability |
| **MAP MCP server** (`docs/mcp-server.md`) | Agent-facing, read-only adapter surface over MAP contracts (specs, schemas, state models, pure validation). Owns no mission truth; not a fifth component kind | Isolator; UCI Gateway Capability; operator-gateway; any domain service |

House vocabulary: write **MAP** when meaning this profile. Do not treat MAP and OMS as synonyms.

### 2.1 Isolator vs “gateway” (read this twice)

You were right to question the earlier MAP wording.

1. **OMS architecture reference for the Mission Package boundary is Isolator**, not “gateway.”  
   Per OMS §6.4: an Isolator is software-only; OMS-facing side uses CAL + Service Contract; it performs data management (format/protocol conversion, rules); it does **not** by itself provide an OMS Capability (though it may *advertise* an external system’s capability inside the package).

2. **UCI does define Gateway\* messages** — a **Gateway Capability** is “synonymous with a Message Processor and/or a product disseminator.” That is a *capability category* in the schema (how you advertise/command a comms message processor), not the OMS UoR named Isolator.

3. **MAP implication**:  
   - When teaching *architecture boundaries* to external systems → say **Isolator** (OMS term).  
   - When teaching *comms message-processor capabilities* in UCI → say **Gateway Capability**.  
   - Keep MAP’s SPIFFE **operator-gateway** as a third, unrelated meaning (identity ingress only).

## 3. Three MAP kinds ↔ OMS elements

```text
     External system (other Mission Package, aircraft systems, C2, safety, …)
                              │
                 ┌────────────┴────────────┐
                 │  OMS ISOLATOR           │  ← architecture boundary UoR
                 │  (MAP: isolator)        │     may advertise foreign Capability
                 └────────────▲────────────┘
                              │ CAL / ASB (OMS Platform infrastructure)
         ┌────────────────────┼────────────────────┐
         │                    │                    │
┌────────┴────────┐  ┌────────┴────────┐  ┌────────┴────────┐
│ OMS SERVICES    │  │ MAP domain svcs │  │ OMS SUBSYSTEM   │
│ (Capabilities)  │  │ Mission/Task/…  │  │ (+ Adapter)     │
│                 │  │ + MAP Platform  │  │ sensors/payloads│
│ UCI Gateway     │  │   domain owner  │  │ MAP: sensor_    │
│ Capability may  │  │ ≠ OMS Platform  │  │ interface       │
│ live here       │  └─────────────────┘  └────────▲────────┘
└─────────────────┘                                 │
                                          device / legacy sensor
```

### 3.1 Sensor / device interface → OMS Subsystem (+ Adapter)

**Job**: Speak to a sensor or effector; translate between device/protocol space and mission contracts; report link health and data freshness.

| Owns | Does **not** own |
|------|------------------|
| Device session / link state | Mission lifecycle |
| Sensor configuration *as applied to the device* | Assignment / task authoritative state |
| Raw or near-raw observation ingress shaping | Whole-vehicle “platform availability” as a mission entity |
| Freshness of *this* sensor feed | Foreign-system isolation (that is Isolator) |

**OMS mapping**: Closest to a **Subsystem** (payloads/sensors with dedicated HW/SW). Legacy gear often uses an **Adapter** *inside* the Subsystem boundary (OMS: Adapter is part of the Subsystem; non-OMS-facing device protocol need not be documented as OMS messages).

**Trust boundary**: device and its driver; treat device data as untrusted until validated.

### 3.2 Platform domain service → MAP concept (≠ OMS Platform)

**Job**: Authoritative owner of **this managed entity’s** platform record for mission management: identity, availability, capability summary, freshness.

| Owns | Does **not** own |
|------|------------------|
| `platform_id` and platform state machine | Sensor device drivers / Subsystem Adapters |
| Availability / assignment eligibility | Tasks and missions |
| Mission-facing capability summary | Foreign platforms’ authoritative state |
| Status freshness | OMS Platform infrastructure (ASB/CAL/OCE) |

**Name collision (critical)**:

| Phrase | Meaning |
|--------|---------|
| **OMS Platform** | Infrastructure UoR — no Capabilities |
| **MAP Platform Service** | Domain service owning the *platform entity* used by planners/operators |
| **AMS GRA “platform”** | The onboard mission system / airframe context AMS GRA slots into |

**Reference in this repo**: `services/platform-service/` — availability scaffold only.

### 3.3 Isolator → OMS Isolator (was mislabeled “system gateway”)

**Job**: Boundary between the Mission Package (or MAP-managed system) and **external** elements. Translate schemas/protocols, enforce isolation policy, quarantine foreign trust. Do **not** become the owner of foreign—or local domain—authoritative state.

| Owns | Does **not** own |
|------|------------------|
| Isolator-local session / mapping tables | Foreign system’s mission/platform truth |
| OMS-facing Service Contract + status (`ServiceStatus`) | Silent mutation of Assignment/Task/Mission rows |
| Reject / quarantine reasons | Operator/AI authentication (**operator-gateway**) |
| Optional advertisement of an *external* Capability inside the package | Being an OMS Subsystem |

**Distinct terms**:

| Term | Role |
|------|------|
| **Isolator** | OMS architecture boundary UoR |
| **UCI Gateway Capability** | Comms message processor / product disseminator *capability* (schema) |
| **operator-gateway** | MAP SPIFFE/identity ingress |

A single deployment may use an Isolator *and* expose a Gateway Capability on the OMS-facing side — still two concepts.

## 4. Decision tree (AI agents: run this first)

Answer in order; stop at the first yes.

1. **Does this primarily talk to a device, sensor, or effector (or legacy payload protocol)?**  
   → Kind = **`sensor_interface`** (OMS: Subsystem / Adapter).
2. **Does this primarily own the lifecycle/status of *this* managed platform *entity* for mission management?**  
   → Kind = **`platform_domain_service`** (MAP-only; not OMS Platform).
3. **Does this primarily isolate/translate to/from elements *external* to the Mission Package (other systems, aircraft buses outside OMS, external C2, safety interfaces)?**  
   → Kind = **`isolator`** (OMS Isolator).  
   If it is specifically a UCI message-processor/product-disseminator capability, also tag **`uci_gateway_capability`** (schema role — usually implemented as Service/Subsystem Capability, sometimes advertised via Isolator).
4. **Otherwise** → Kind = **`domain_service`** (Mission, Task, Assignment, Track, Debrief, …).

If two answers feel true, you have **two components**, not one.

## 5. Worked examples

### Example A — EO/IR turret on an aircraft (OMS-shaped)

| Piece | MAP kind | OMS / UCI term |
|-------|----------|----------------|
| Turret HW + control/software presenting EO/IR Capability | `sensor_interface` | **Subsystem** (+ Adapter if legacy) |
| Software owning “Aircraft A AVAILABLE/ASSIGNED” for planners | `platform_domain_service` | *Not* OMS Platform |
| Soft boundary to flight-safety / non-OMS aircraft systems | `isolator` | **Isolator** |
| Message processor that disseminates products off-board | often Capability on a Service/Subsystem | **UCI Gateway Capability** |
| Assign Aircraft A to Mission 12 | `domain_service` | OMS Service (or MAP service implementing similar ownership) |

**Anti-pattern**: One “SensorService” that also flips platform availability, hosts the Isolator, and accepts off-board tasking.

### Example B — Ground mission management (MAP) talking to an onboard AMS GRA / OMS package

| Piece | MAP kind | Notes |
|-------|----------|-------|
| Onboard MFA/MFP/MPS stack | *Onboard AMS GRA* | Not a ground GRA |
| Soft boundary from ground MAP into the aircraft Mission Package | `isolator` (on the package side) and/or MAP-side peer adapter | OMS term remains Isolator at the package boundary |
| Ground registry of managed vehicles | `platform_domain_service` | MAP entity ownership |
| Mission planning API on the ground | `domain_service` | MAP Mission aggregate |

**Do not** describe AMS GRA as the ground specification. Ground systems may *peer with* AMS GRA–compliant aircraft; AMS GRA itself is onboard.

### Example C — Naming hygiene

| Name | Prefer | Avoid |
|------|--------|-------|
| Boundary to external system | `…-isolator` / kind `isolator` | Calling it only “gateway” without OMS context |
| UCI message processor Capability | `uci_gateway_capability` / GatewayCapability docs | Equating it with Isolator |
| SPIFFE human/AI ingress | `operator-gateway` | Using it as the OMS peer boundary |
| Device-facing code | `sensor_interface` / Subsystem Adapter | `sensor-gateway` |

## 6. Templates for other AIs

Copy into a new `SERVICE.md` (or design note) **before** writing code. Fill every `{{placeholder}}`. Do not invent HTTP routes or event types absent from `schemas/` / OpenSpec — propose contracts first (`AGENTS.md`).

### 6.1 Classification checklist (required)

```markdown
# Component classification

- Proposed name: {{name}}
- Kind (pick one): sensor_interface | platform_domain_service | isolator | domain_service
- Optional schema role: uci_gateway_capability | none
- OMS element analogy: Subsystem(+Adapter) | (none — MAP platform entity) | Isolator | Service
- Decision-tree step that matched: {{1-4}}
- Authoritative data this component owns: {{list}}
- Authoritative data this component must NEVER own: {{list}}
- Upstream trust boundary: {{device | local services | external-to-mission-package | operator}}
- Downstream consumers: {{list}}
- Correlation: how `correlation_id` / `causation_id` enter this component: {{describe}}
- Distinct from nearby kinds: {{one sentence each — especially Isolator vs Gateway Capability vs operator-gateway}}
```

### 6.2 Sensor / device interface — `SERVICE.md` template

```markdown
# {{SensorOrDevice}} Interface

## Kind
sensor_interface

## OMS analogy
Subsystem (payload/sensor); Adapter if bridging legacy device protocols.

## Responsibility
Adapt {{device}} between {{protocol_or_bus}} and MAP/OMS-facing contracts.
Own link/session state and applied device configuration. Do not own mission,
assignment, or MAP platform-entity availability. Do not act as Isolator.

## Authoritative data
- `{{device_id}}`
- link_state (e.g. DISCONNECTED | CONNECTING | READY | DEGRADED | FAILED)
- applied_config_version
- feed_freshness (timestamp / quality)

## Non-goals
- Mission / task / assignment commands
- Declaring the whole platform entity AVAILABLE/UNAVAILABLE
- Mission Package isolation from external systems (that is isolator)

## Commands (local / trusted callers only)
- `Apply{{Sensor}}Config`
- `Reset{{Sensor}}Link`

## Queries
- `Get{{Sensor}}Status`
- `Get{{Sensor}}Config`

## Events
- `{{Sensor}}LinkStateChanged` — state-transition-event envelope when productized
- Observation/product events — only after schema exists in `schemas/`

## State machine
DISCONNECTED -> CONNECTING -> READY
READY -> DEGRADED -> READY | FAILED
* -> DISCONNECTED (intentional teardown)

## Trust and validation
- Treat device bytes as untrusted until validated against {{schema_or_checks}}.
- Actor identity from VerifiedActorContext / SPIFFE — never from device payload.

## Observability
health, readiness, status, capabilities, dependencies, version, metrics.
Distinguish: process health ≠ device link state ≠ data freshness.
```

### 6.3 Platform domain service — `SERVICE.md` template

```markdown
# Platform Service (MAP domain)

## Kind
platform_domain_service

## OMS analogy
None directly. **Not** the OMS Platform UoR (infrastructure).
Do not confuse with AMS GRA onboard layers.

## Responsibility
Own authoritative state for **this managed** platform entity
`{{platform_id}}`: availability, status, and capability summary used by
mission management. Not a device driver. Not an Isolator.

## Authoritative data
- `platform_id`
- platform state (see state machine)
- capability_summary
- status_freshness

## Non-goals
- Sensor/effector protocols (Subsystem/Adapter)
- Foreign platform truth (claims enter via Isolator, owning service decides)
- Operator authentication (operator-gateway)
- Implementing ASB/CAL/OCE (OMS Platform)

## Commands
- `TransitionPlatform` — validated; atomic with outbox event

## Queries
- `GetPlatform`
- `ListPlatformEvents`

## Events
- `StateTransitioned` with `entity.type` `Platform`, conforming to
  `schemas/events/state-transition-event.schema.json`

## State machine
AVAILABLE -> ASSIGNED, UNAVAILABLE
ASSIGNED -> AVAILABLE, UNAVAILABLE
UNAVAILABLE -> AVAILABLE
```

### 6.4 Isolator — `SERVICE.md` template

```markdown
# {{PeerOrExternal}} Isolator

## Kind
isolator

## OMS analogy
OMS Isolator (UoR). Software-only. OMS-facing side uses CAL + Service Contract.
Optional: advertise an external Capability inside the package without owning it.

## Optional UCI role
uci_gateway_capability: {{yes/no — only if this also *is* a message processor /
product disseminator Capability; usually keep as a separate Capability owner}}

## Responsibility
Isolate {{external_system}} from the Mission Package / MAP core.
Translate schemas and IDs. Quarantine foreign trust. Never become authoritative
owner of foreign—or local—domain state.

## Authoritative data (isolator-local only)
- `peer_link_id` / session state
- id_map: local_id ↔ foreign_id
- last_ingress_at / last_egress_at
- quarantine / reject reasons

## Non-goals
- Owning Mission / Task / Assignment / Platform-entity rows
- Accepting foreign commands as local state without the owning service
- Replacing operator-gateway for human/AI identity
- Being an OMS Subsystem

## Ingress path (external → package/MAP)
1. Authenticate peer / external interface per Service Contract.
2. Validate payload against {{foreign_or_uci_schema}}.
3. Map foreign IDs → local IDs (unknown → reject or hold).
4. Emit a **command request** or **claim** to the owning service —
   owning service decides validity.
5. Journal isolator decisions with correlation IDs.

## Egress path (package/MAP → external)
1. Subscribe to allowed local events / OMS topics only.
2. Map local → external IDs and schemas.
3. Send; record delivery/failure without rewriting local history.

## Events (isolator-local)
- `PeerLinkStateChanged` / isolator ServiceStatus equivalent
- `ForeignMessageRejected` (reason_code required)
- `IdMappingUpserted` (if operationally meaningful)

## Policy sketch
| Caller | May |
|--------|-----|
| External peer | Reach isolator non-OMS-facing side only |
| Isolator | Call owning services' command/query APIs per allow-list |
| Isolator | MUST NOT write other services' DBs directly |
```

### 6.5 Ordinary domain service reminder

For Mission / Task / Assignment / Track / Debrief, use `docs/MMA-001-principles.md` §4 and Assignment/Task `SERVICE.md`. Still fill §6.1.

### 6.6 Minimal contract stub (propose before coding)

```markdown
# Contract proposal: {{name}}

## Kind
{{sensor_interface | platform_domain_service | isolator | domain_service}}

## OMS / UCI mapping
{{Subsystem+Adapter | MAP platform entity | Isolator | Service}} /
{{uci_gateway_capability | none}}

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

1. Complete **§6.1 Classification checklist**.
2. **Route to other standards** via `docs/standards-routing.md` (OMS / UCI / AMS GRA / A-GRA / product standards). Do not invent sensor or autonomy detail that those standards already own.
3. Copy **§6.2 / §6.3 / §6.4** into `services/{{name}}/SERVICE.md` (or a design note).
4. New commands/events → update `schemas/` and OpenSpec **first**.
5. Apply MMA-001 (ownership, state machine, outbox, correlation, health).
6. Keep **three separate “gateway-ish” words**:
   - **Isolator** (OMS architecture boundary)
   - **Gateway Capability** (UCI schema)
   - **operator-gateway** (MAP identity)

## 8. Relationship to the illustrative service table

| Table row | Default MAP kind | OMS / UCI analogy |
|-----------|------------------|-------------------|
| Platform Service | `platform_domain_service` | ≠ OMS Platform |
| Sensor Service | often `sensor_interface` | Subsystem (+ Adapter); split if also domain façade |
| Mission / Assignment / Task / … | `domain_service` | Service-like ownership |
| *(add when needed)* External / peer bridge | `isolator` | **Isolator** |
| Comms message processor / product disseminator | Capability on Service/Subsystem (+ optional Isolator) | **UCI Gateway Capability** |
| operator-gateway | identity ingress | not an OMS UoR |

## 9. Honesty beads (prototype limits)

- Docs teach boundaries; this repo does not yet ship reference Isolator or Subsystem Adapter code.
- `services/platform-service/` remains a minimal MAP availability scaffold.
- Full UCI catalogs and AMS GRA MPU volumes stay out of tree; MAP adapts to them at Isolator/Capability boundaries without forking those standards into MAP schemas.
- Earlier MAP drafts used “system gateway” for the Isolator role — that wording is retired here to stay faithful to OMS.
