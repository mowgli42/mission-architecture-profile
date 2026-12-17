---
contract: detection-service
format: map-contract/1
version: 1.0.0
title: Detection Service
kind: service
owner: detection-service
externals:
- sensor
endpoints: []
messages:
- name: ThreatDetected
  kind: event
  fields:
  - name: threat_id
    type: string
    required: true
  - name: detected_at
    type: string
    required: false
    notes: 'BUG: optional, fusion requires it'
  - name: confidence
    type: string
    required: true
    notes: 'BUG: "HIGH"/"LOW" text, fusion needs a 0..1 number'
  - name: threat_class
    type: string
    required: true
    enum:
    - air
    - surface
    - drone
    notes: 'BUG: drone is not in the dictionary'
  - name: location.lat
    type: number
    required: true
    notes: 'BUG: no location.lon'
  - name: sensor_id
    type: string
    required: false
produces:
- ThreatDetected
consumes: []
---

<!-- Test fixture for scripts/lint_contracts.py. Format: contracts/README.md -->

# Detection Service (fixture)

Mismatch fixture: this detection contract drifted from what fusion needs.

## 4. Messages

### Message: ThreatDetected

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `threat_id` | string | yes | `threat_id` |  |
| `detected_at` | string | no | `detected_at` | BUG: optional, fusion requires it |
| `confidence` | string | yes | `confidence` | BUG: "HIGH"/"LOW" text, fusion needs a 0..1 number |
| `threat_class` | string | yes | `threat_class` | BUG: drone is not in the dictionary |
| `location.lat` | number | yes | `location.lat` | BUG: no location.lon |
| `sensor_id` | string | no | `sensor_id` |  |

## 5. Sequence diagrams

```mermaid
sequenceDiagram
    participant S as sensor
    participant DET as detection-service
    participant FUS as fusion-service
    S->>DET: ThreatDetected
    DET-)FUS: ThreatDetected
```
