# UCI Message Map — Own-platform state vs sensor products vs tasking

**Audience**: Agents implementing MAP who need to know which **UCI** messages/fields carry what — without inventing parallel schemas.  
**Sources**: UCI schema annotations (v2.5 family / Minimal + element docs); UCI Schema Style & Design (Capability pattern); OMS messaging uses UCI as the Message Set.  
**Rule**: Prefer typed Capability / Entity / Task / DMPI messages. Treat Opaque and NameValuePair as **explicit escapes** from the standard taxonomy.

This is a **field guide to the schema**, not an operational kill-chain playbook. Programs still apply ROE, consent, and safety constraints outside MAP.

## 1. The “bypass the standard” knobs

You are remembering real escape hatches. In UCI they show up in more than one place:

| Mechanism | What it is | What it bypasses | MAP posture |
|-----------|------------|------------------|-------------|
| **Opaque Capability** (`OpaqueCapability`, `OpaqueCapabilityStatus`, `OpaqueSettingsCommand`, …) | Capability category for when “the type of payload cannot be published” | Typed Capability taxonomy; **cannot** be used in Task allocation / `MissionPlanCommand` route planning | Prefer a typed Capability. If Opaque is required, journal that fact; do not pretend it is discoverable for planners |
| **`NameValuePairType`** (`Name` + typed `Value` choice) | “Attribute that is **not defined** by other types or structures” | Structured status/taxonomy fields | Allowed for vendor detail; **not** a substitute for Identity, Task, or Capability contracts |
| **`ComponentDetailedStatus*`** (extends NameValuePair) | Generic component status “similar to SubsystemStatusDetailed” / vendor-specific | Typed component status | Same as NameValuePair |
| **`SubsystemStatus.ExtendedStatus`** (PET / polymorphic extension) | Subsystem-specific status extension point | Fixed SubsystemStatus fields | Document in Service Contract; do not put mission Entity identity here |
| **Program-specific / Unapproved message sets** (UCI + OMS) | Local schema changes not (yet) in baseline UCI | Interoperability with other Mission Packages | OMS: Unapproved messages are a compliance problem; MAP should not invent them casually |
| **`File` / `FileLocation`** | Metadata for content whose **format is specified outside UCI** | UCI Product typing | Pair with OMS Data Transfer + product standard (e.g. MISP) |
| **`SystemStatus.ActivityBy`** | Activity **not otherwise represented** by Tasks / Capability commands | Task/Command model | Prefer Task/Command when one exists |

**Opaque (schema intent, paraphrased):** advertise minimum status; limit C2 to MDF/settings updates; do **not** use for task allocation or route planning; only use when payload type cannot be published.

## 2. Two planes of information (keep them separate)

```text
 OWN PLATFORM / SERVICES                         ABOUT THE WORLD
 (who we are, what we can do)                    (what sensors see / produce)
 ┌─────────────────────────────┐                 ┌─────────────────────────────┐
 │ SystemStatus                │                 │ Entity (+ fusion / mgmt)    │
 │ PositionReport              │                 │ Identity.StandardIdentity   │
 │ NavigationReport            │                 │ Product / File(+Location)   │
 │ ServiceStatus               │                 │ [Sensor]Activity outputs    │
 │ SubsystemStatus             │                 │ Threat / emitter fields     │
 │ [Capability]Capability      │                 └──────────────▲──────────────┘
 │ [Capability]CapabilityStatus │                                │
 │ [Capability]Activity (ours)  │                     sensor Capability Commands
 └─────────────────────────────┘                     / Tasks produce these
```

MAP analogy: left plane ≈ platform domain + service health; right plane ≈ sensor_interface products / tracks; joining them without ownership rules is how agents invent “one SensorService that owns everything.”

## 3. Own-platform: state, position, capabilities

### 3.1 Station-keeping / self status (typical set)

UCI documents a **station-keeping series** reported by most Systems:

| Message | Role | Key fields (illustrative) |
|---------|------|---------------------------|
| **`PositionReport`** | Where the System is | Position / kinematics (see message MDT in full schema) |
| **`NavigationReport`** | Nav state | Navigation quality / mode |
| **`SystemStatus`** | System rollup | `SystemID`, `SystemState`, `SystemStateReason`, `Identity`, `Communications`, `SubsystemID[]`, `CapabilityID[]`, `ServiceID[]`, `PlatformStatus`, … |
| **`[Capability]CapabilityStatus`** | Per-capability availability | Availability state machine (Capability pattern) |
| **`[Capability]Activity`** | What *our* capabilities are doing | Active/scheduled activities for that Capability category |

### 3.2 Service vs Subsystem vs System

| Message | Key fields | States (schema / style guide) |
|---------|------------|-------------------------------|
| **`ServiceStatus`** | `ServiceID`, `TimeUp`, **`ServiceState`**, `ServiceStateReason`, settings | `INITIALIZING`, `NORMAL`, `DEGRADED`, `PAUSED`, `INOPERABLE` |
| **`SubsystemStatus`** | `SubsystemID`, **`SubsystemState`**, reasons, settings, `About`, `ExtendedStatus`, components | OMS/UCI Subsystem state machine (OFF…OPERATE… etc. in OMS; UCI enumerations in schema) |
| **`SystemStatus`** | See above; links to child Subsystem/Service/Capability IDs | `SystemState` (+ reasons / predicted windows) |

**Position** for *this* platform lives in the station-keeping series (`PositionReport` / nav), not inside Entity messages about *other* objects.

**Capabilities** are advertised and statused with the Capability message group pattern (Style & Design):

`Capability` → `CapabilityStatus` → `Activity`  
plus `SettingsCommand` / `Command` (+ Status) as needed.

## 4. Sensor plane: entities detected and products produced

| Concern | Message family | Notes |
|---------|----------------|-------|
| Detected / tracked object | **`Entity`** (+ Entity management / fusion messages) | About *other* entities — not SystemStatus |
| Friend / hostile characterization | **`Identity` → `Standard` → `StandardIdentity`** | Enum below |
| Classification / type detail | `Identity.Environment`, `Platform`, `Specific`, `Emitter`, `EOB`, … | Deeper than hostile bit |
| IFF contributions | `IFF_*` types / IFF Capability + consent | Distinct from StandardIdentity declaration |
| Sensor products (imagery, files) | **`Product`** metadata and/or **`File` + `FileLocation`** | File content format often **outside** UCI; OMS Data Transfer + MISP/etc. |
| What the sensor Capability is doing | e.g. **`EO_IR_Activity`**, **`AMTI_Activity`**, **`ESM_Activity`**, … | Pair with CapabilityStatus |

### 4.1 “Is an entity hostile?”

Primary typed field:

**`IdentityType.Standard` → `StandardIdentityType.StandardIdentity` → `StandardIdentityEnum`**

| Value | Schema sense (short) |
|-------|----------------------|
| `PENDING` | Not yet subjected to identification |
| `UNKNOWN` | Evaluated but not identified |
| `ASSUMED_FRIEND` | Assumed friend from characteristics/behavior/origin |
| `FRIEND` | Declared friendly nation |
| `NEUTRAL` | Neither supporting nor opposing |
| `SUSPECT` | Potentially hostile |
| `HOSTILE` | Declared opposing / threat to friendly forces |
| `UNDEFINED` | Not yet evaluated |

Optional sibling: **`Allegiance`** (`CountryCodeType`).  
Do **not** encode hostile/friend only in `NameValuePair` or Opaque settings if `StandardIdentity` applies.

## 5. Tasking a sensor (typed path)

UCI separates **planning Task** from **direct Capability Command**:

| Step | Messages | Purpose |
|------|----------|---------|
| Discover | `[Sensor]Capability` (e.g. EO/IR, AMTI, ESM, …) | What the Subsystem/System can do |
| Availability | `[Sensor]CapabilityStatus` | Can it be used *now* |
| Plan / allocate (often) | **`Task`** (collection / ISR-class tasks, etc.) | Machine-to-machine allocation to a System; may affect mission plan |
| Direct invoke / tweak | **`[Sensor]Command`** | Direct interaction with Capability host; generally **not** expected to replan the host route; shared-resource control via Control* messages |
| Observe work | `[Sensor]Activity`, CommandStatus | What is running / accepted / rejected |
| Consume results | `Entity`, `Product` / `FileLocation`, … | World-state and products |
| Consent (when required) | e.g. `ESM_ConsentRequest`, `IFF_ConsentRequest`, `AO_ConsentRequest`, … | Capability-specific consent pairs |

**Minimum field ideas agents should expect to wire (names vary by Capability MDT):**

- Capability identity: `CapabilityID`  
- Target of collect: Entity ID and/or geography / zone (Capability-specific)  
- Timing / constraints / rank (Task and Command patterns)  
- Correlation to Mission / RequirementSet when planning  
- Acceptance via `*CommandStatus` / Activity updates  

**Opaque path (discouraged for sensors you can publish):** only settings/MDF — **not** first-class Task allocation.

## 6. Tasking a weapon / strike (typed path)

Again: schema map, not ROE.

| Step | Messages | Purpose |
|------|----------|---------|
| Discover weapon Capability | **`StrikeCapability`** | Advertise strike Capability |
| Availability | **`StrikeCapabilityStatus`** | Weapon/MDF availability |
| Allocate work | **`Task`** (strike-class Task against entity or location) | Planning / allocation abstraction |
| Aimpoint structure | **`DMPI`**, **`DMPI_Designation`**, **`DMPI_DesignationRequest`**, **`DMPI_Pattern`**, **`DMPI_Status`**, cancel commands | Desired/designated mean point of impact lifecycle |
| Direct Capability invoke | **`StrikeCommand`** (Capability vs Activity choices) | Manual invoke / modify interactive Strike Activity; distinct from Strike Task |
| Execution picture | **`StrikeActivity`** | In-work / scheduled / failed strike activities |
| Consent / authorization | **`ConsentRequest`** (+ status); Authorization messages where used | Consent to perform; user/system authorization to task |
| Effects planning (broader) | **`Effect`**, **`Action`**, cancel commands | Higher planning inputs that Tasks/DMPIs relate to |

**Closing a “kill chain” in schema terms** is a *pipeline of typed objects*, roughly:

1. **Find / track** — sensor Capability → `Entity` (+ kinematics/quality in Entity family)  
2. **Identify** — `Identity.StandardIdentity` (+ environment/platform/specific as available); IFF if used  
3. **Fix / target** — maintain Entity; produce/refine aimpoints via **DMPI_***  
4. **Task** — Strike **`Task`** allocated to a System; optional MissionPlan impacts  
5. **Engage** — **`StrikeCommand`** / Strike Activity; stores/weapons as modeled (e.g. Identity/`StoreType` where applicable)  
6. **Assess** — Activity/Status, DMPI_Status, product/BDA artifacts as the program defines in typed messages — **not** Opaque blobs if assessment must interoperate  

Fields that commonly gate interoperability (check each message’s MDT in the full schema):

- Stable IDs: `Entity` ID, `CapabilityID`, `SystemID`, `Task` ID, `DMPI_ID`  
- `StandardIdentity` (and allegiance when used)  
- Spatial: Entity location / DMPI location  
- Temporal: windows on Task/Activity  
- Control: Authorization / Consent status  
- Outcome: CommandStatus, Activity state, DMPI_Status  

## 7. How this plugs into MAP

| MAP kind | Prefer UCI | Avoid |
|----------|------------|-------|
| `platform_domain_service` | SystemStatus / PositionReport / CapabilityID rollups as *claims* into MAP ownership | Stuffing Entity detections into platform availability |
| `sensor_interface` | Typed `[Sensor]Capability|Command|Activity` + Entity/Product | OpaqueCapability for a publishable EO/IR or radar |
| `isolator` | Translate external → typed UCI on OMS-facing side | Shipping only NameValuePairs across the Isolator as “interop” |
| `domain_service` (task/track) | Task, Entity fusion/management, Strike/DMPI as owned workflows | Parallel free-text “hostile=true” fields |
| Autonomy (A-GRA) | Same UCI objects on A-GRA interfaces; MAP journals decisions | Opaque for autonomous engage loops that must be auditable |

## 8. Agent checklist (copy into design notes)

```markdown
## UCI exchange design

- Own-platform messages we publish/subscribe: {{SystemStatus, PositionReport, ServiceStatus, SubsystemStatus, Cap*}}
- World-state messages: {{Entity, Product/File, …}}
- Hostile/identity field: Identity.Standard.StandardIdentity = {{enum}}
- Sensor tasking path: Task? {{y/n}} + {{Capability}}Command? {{y/n}}
- Weapon/strike path: Strike Task / StrikeCommand / DMPI_* / Consent? {{list}}
- Escape hatches used: Opaque? {{y/n}} NameValuePair? {{y/n}} ExtendedStatus? {{y/n}}
- If any escape hatch is yes: why typed Capability/Entity/Task is impossible: {{reason}}
- MAP journal: which of the above become auditable events (IDs + correlation only vs full payload)
```

## 9. Honesty beads

- Field lists are **illustrative** from public UCI annotations; always verify against the program’s UCI revision (full schema, not only Minimal).  
- MAP does not ship UCI XSDs; this doc **routes** agents to them (`docs/standards-routing.md`).  
- Consent, Authorization, and ROE are **program/legal** overlays — schema presence ≠ permission to engage.
