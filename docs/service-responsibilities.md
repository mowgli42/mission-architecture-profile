# Illustrative Service Responsibilities

These are starting points for a ground mission-management system. They are not exhaustive.

**Before treating every row as the same kind of component**, read `docs/component-taxonomy.md` (sensor/device interface vs platform domain service vs system gateway vs ordinary domain service). Templates for AI agents live there.

| Service | Responsibility | Authoritative Data | Default kind |
|---------|----------------|--------------------|--------------|
| Mission Service | Mission lifecycle and overall progress | Mission state, phase, priorities | domain_service |
| Platform Service | This system's platform availability and status | Platform status, availability, freshness | platform_domain_service |
| Assignment Service | Primary ownership and supporting assignments | Assignment relationships | domain_service |
| Task Service | Task lifecycle and completion | Task state, progress, blocking conditions | domain_service |
| Operator Service | Operator availability and workload | Operator status, assignments | domain_service |
| Sensor Service | Sensor configuration and status (prefer a device interface; split if it also owns mission-facing products) | Sensor config, status | sensor_interface (often) |
| Track Service | Track information and provenance | Tracks and their provenance | domain_service |
| Event Service | Mission event history | Operational event journal | domain_service |
| Debrief Service | Mission reconstruction and analysis | Derived reconstructions (read-only) | domain_service |
| *(add when needed)* System / peer gateway | Bridge to other platforms, C2, OMS/AMS GRA peers | Link state, ID maps, reject reasons — not foreign domain truth | system_gateway |

**Ownership rule**: Only the owning service may accept commands that mutate its authoritative data. Other services request changes via commands.

**Name collision**: MAP “Platform Service” is a domain owner for the platform *entity*. It is not a synonym for OMS “platform services.” System gateways are not the SPIFFE `operator-gateway` (identity ingress).
