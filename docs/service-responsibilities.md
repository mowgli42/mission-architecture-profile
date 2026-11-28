# Illustrative Service Responsibilities

These are starting points for a ground mission-management system. They are not exhaustive.

| Service | Responsibility | Authoritative Data |
|---------|----------------|--------------------|
| Mission Service | Mission lifecycle and overall progress | Mission state, phase, priorities |
| Platform Service | Aircraft/platform availability and status | Platform status, availability, freshness |
| Assignment Service | Primary ownership and supporting assignments | Assignment relationships |
| Task Service | Task lifecycle and completion | Task state, progress, blocking conditions |
| Operator Service | Operator availability and workload | Operator status, assignments |
| Sensor Service | Sensor configuration and status | Sensor config, status |
| Track Service | Track information and provenance | Tracks and their provenance |
| Event Service | Mission event history | Operational event journal |
| Debrief Service | Mission reconstruction and analysis | Derived reconstructions (read-only) |

**Ownership rule**: Only the owning service may accept commands that mutate its authoritative data. Other services request changes via commands.
