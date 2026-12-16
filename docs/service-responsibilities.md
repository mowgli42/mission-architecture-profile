# Illustrative Service Responsibilities

These are starting points for a ground mission-management system. They are not exhaustive.

**Before treating every row as the same kind of component**, read `docs/component-taxonomy.md` (sensor/device interface vs platform domain service vs **OMS Isolator** vs ordinary domain service; and Isolator ≠ UCI Gateway Capability). Templates for AI agents live there.

| Service | Responsibility | Authoritative Data | Default kind |
|---------|----------------|--------------------|--------------|
| Mission Service | Mission lifecycle and overall progress | Mission state, phase, priorities | domain_service |
| Platform Service | This managed platform entity’s availability and status | Platform status, availability, freshness | platform_domain_service (≠ OMS Platform) |
| Assignment Service | Primary ownership and supporting assignments | Assignment relationships | domain_service |
| Task Service | Task lifecycle and completion | Task state, progress, blocking conditions | domain_service |
| Operator Service | Operator availability and workload | Operator status, assignments | domain_service |
| Sensor Service | Sensor configuration and status (prefer Subsystem/Adapter-style interface; split if it also owns mission-facing products) | Sensor config, status | sensor_interface (often) |
| Track Service | Track information and provenance | Tracks and their provenance | domain_service |
| Event Service | Mission event history | Operational event journal | domain_service |
| Debrief Service | Mission reconstruction and analysis | Derived reconstructions (read-only) | domain_service |
| *(add when needed)* Isolator | Boundary to elements external to the Mission Package | Link/session, ID maps, reject reasons — not foreign domain truth | isolator (OMS term) |

**Ownership rule**: Only the owning service may accept commands that mutate its authoritative data. Other services request changes via commands.

**Name collisions**: MAP “Platform Service” owns the platform *entity* — it is not the OMS Platform (infrastructure). Prefer **Isolator** for package boundaries (not “system gateway”). UCI **Gateway Capability** is a message-processor capability, not the Isolator UoR. SPIFFE `operator-gateway` is identity ingress only. **AMS GRA is onboard**, not a ground GRA.
