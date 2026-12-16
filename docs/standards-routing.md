# Standards Routing — After MAP Classification

**Audience**: AI agents that have just classified a component (`docs/component-taxonomy.md`) and need the **next** place to look for sensor, autonomy, or onboard-architecture detail.  
**Rule**: MAP does not re-author OMS, UCI, AMS GRA, or A-GRA. MAP names the hole and routes.

## 1. Who owns what

| Layer | Owns | Does not own |
|-------|------|--------------|
| **MAP** (this repo) | Operable implementation: authoritative ownership, state machines, auditable events, correlation, reconstruction, agent templates | Wire protocols, Mission Package UoR compliance, aperture/MPU procurement, autonomy vehicle interfaces |
| **OMS** | Mission Package UoRs (Platform, Subsystem, Service, Isolator), ASB/CAL/OCE, four data-exchange types, Service Contracts, compliance tiers | Ground enterprise apps; MAP journal semantics |
| **UCI** | Message shapes + interaction primitives (Capability / Command / Status / Activity, …) | Transport; Isolator as a UoR |
| **AMS GRA** | **Onboard** mission-system decomposition: MFA/MFP/MPS, MPUs, Skills, MEL IDDs, ABB+ASB, MASI, Resource Management | Ground C2 architecture; MAP domain ownership |
| **A-GRA** (Autonomy GRA) | Interfaces around **mission autonomy** (vehicle, mission systems, C2, peer-to-peer, planning, debrief) | Sensor aperture hardware; MAP debrief *proof* rules |
| **Product / waveform standards** | e.g. MISP (motion imagery), STANAG 4607 (GMTI), Link-16-related special signals — as cited by OMS data-transfer / special-signal tables | MAP service anatomy |

## 2. Classify → route

Complete taxonomy §6.1, then open the matching row before writing contracts.

| MAP kind / tag | Primary standard detail | Also open when… |
|----------------|-------------------------|-----------------|
| `sensor_interface` | **OMS** §6.2 Subsystem (+ Adapter appendix); **UCI** Capability family for that sensor class (EO/IR, RADAR, ESM, …) | Shared RF/IR apertures → **AMS GRA** MFA MPU + **RF/IR MEL IDDs**; motion imagery products → **MISP** (via OMS Data Transfer tables); GMTI products → **STANAG 4607** |
| `platform_domain_service` | **MAP** Platform Service ownership (entity availability) | Onboard track/resource/health behaviors → **AMS GRA** MPS + Resource Management + **MASI**; do **not** treat this as OMS Platform PDD work |
| `isolator` | **OMS** §6.4 Isolators + Isolator checklist / Service Contract (OMS-facing) | Cyber constraints → OMS cybersecurity guide; external waveforms/C2 → program-specific + UCI as applicable |
| `uci_gateway_capability` | **UCI** GatewayCapability / GatewayCommand / GatewayActivity / Status (message processor / product disseminator) | Often paired with an Isolator or Service — keep UoR vs Capability distinct |
| Own-platform vs sensor products vs tasking | **`docs/uci-message-map.md`** — ServiceStatus / SystemStatus / PositionReport vs Entity / Product vs Task / Strike / DMPI; **Opaque** + **NameValuePair** escape hatches | Prefer typed Capability/Entity/Task; do not bypass with Opaque when the payload type can be published |
| `domain_service` (task, track, fusion, assignment, …) | **OMS** Service + **UCI** Capability category for that function | Composed across MFA/MFP/MPS → **AMS GRA Skill** (Software Architecture + OMS/AMS GRA Service MPUs) |
| Autonomy / collaborative behaviors | **A-GRA** Level-1 interfaces (vehicle, mission systems, C2, peer-to-peer, planning, debrief); UCI + autonomy extensions | Onboard execution resources → **AMS GRA** Skills/MPS; MAP still journals decisions and correlation |
| `operator-gateway` | **MAP** `docs/spiffe-identity.md` only | Never substitute for Isolator or A-GRA C2 interface |

## 3. OMS / AMS GRA concepts MAP does not yet teach

Agents should treat these as **known holes** (route out; do not invent inside MAP):

### 3.1 OMS architecture & exchanges

| Concept | Why it matters | MAP today |
|---------|----------------|-----------|
| Mission Package + MPW | Top-level composition of UoRs | Missing |
| OMS Platform (ASB, CAL, OCE, time/position, storage) | Infrastructure; **no Capabilities** | Vague “runtime infrastructure” |
| UoR artifacts (Service Contract, SDD, PDD, MPW) | Replaceability / acquisition | Only `SERVICE.md` |
| Compliance tiers + VCRM | Program adoption path | Separate MAP conformance |
| Four data exchanges | Messaging **and** Data Transfer, Special Signals, Security IE | Mostly command/query/event |
| Capability model | Discover / task / command Capabilities; ServiceStatus / SubsystemStatus | Flat service list |
| Adapter patterns (App. A-1) | Legacy sensor integration | Mention only |

### 3.2 AMS GRA onboard model

| Concept | Why it matters | MAP today |
|---------|----------------|-----------|
| MFA / MFP / MPS layers | Separates aperture, processing, mission processing | Missing |
| ABB vs ASB | Sensor product path vs service messaging | Missing |
| MPU levels 1–3 | What is independently procurable | Missing |
| Skill / Local Function | “App” composition across layers | Missing — agents overuse “service” |
| MEL (RF/IR) | Skill ↔ aperture interface | Missing |
| MASI | Cross-MPU health/status API | MAP `/health` only |
| Resource Management | Sensing/processing resource allocation | Missing |
| PVI, Armament, Assembly, CDS, CU, CMM | Specific onboard concerns | Route only |

### 3.3 Autonomy

| Concept | Why it matters | MAP today |
|---------|----------------|-----------|
| A-GRA six Level-1 interfaces | Boundary around mission autonomy | Missing routing |
| Mission Autonomy vs Flight Autonomy | Safety / airworthiness split (program language) | Missing |
| Autonomy decisions as auditable MAP events | Debrief / Principle 5 | MAP rules apply; no A-GRA bridge yet |

## 4. Sensor detail ladder (example)

Use this when kind = `sensor_interface`:

1. **MAP** — ownership, link state, freshness, events (taxonomy §6.2).  
2. **OMS** — Subsystem vs Adapter; which exchange type (Messaging vs Data Transfer vs Special Signal).  
3. **UCI** — Capability / Command / Status / Activity messages for that capability class.  
4. **AMS GRA** (if aperture-shared onboard) — MFA + MEL IDD; maybe Local Function on the aperture; Skill on DPP.  
5. **Product standard** — e.g. MISP for motion imagery, STANAG 4607 for GMTI, as required by OMS DT tables.

Stop inventing step-4/5 detail inside MAP schemas.

## 5. Autonomy detail ladder (example)

1. **MAP** — who owns the decision record; correlation; reconstructable history.  
2. **A-GRA** — which of the six interfaces the change touches.  
3. **UCI (+ autonomy extensions)** — message shapes for those exchanges.  
4. **AMS GRA** — which Skill/MPU executes supporting mission functions.  
5. **OMS Isolator** — only if crossing the Mission Package boundary to external peers/C2.

## 6. What MAP should add later (honest backlog)

Highest leverage for agent-shaping (docs first, then stubs):

1. **Capability + Skill vocabulary** alongside “service.”  
2. **Four OMS data-exchange types** in MMA-001 / skill (especially Data Transfer for sensor products).  
3. **Sensor ladder** (Subsystem/Adapter vs MFA/MEL) in taxonomy examples.  
4. **A-GRA routing** (this document) kept current.  
5. Optional: `SERVICE.md` ↔ OMS Service Contract field mapping (without claiming compliance).  
6. Deepen `docs/uci-message-map.md` with program-pinned UCI revision excerpts (Entity/Task MDT field tables).

## 7. Skill hook

After taxonomy classification:

1. Open the **§2** row for that kind.  
2. List the **external documents** you will follow (OMS section, UCI messages, AMS GRA volume, A-GRA interface, product standard).  
3. Only then propose MAP contracts / OpenSpec — and only for MAP-owned fields.

Sources consulted for this routing: OMS Standard v2.5 (OMSC-STD-001); UCI Gateway Capability + schema families; AMS GRA v14 catalog summaries (amsgra.org); A-GRA public descriptions (Autonomy GRA Level-1 interfaces). Treat official OACWG / AFLCMC repositories as authoritative when they disagree with secondary summaries.
