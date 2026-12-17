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
    required: true
  - name: confidence
    type: number
    required: true
  - name: threat_class
    type: string
    required: true
  - name: location.lat
    type: number
    required: true
  - name: location.lon
    type: number
    required: true
  - name: sensor_id
    type: string
    required: false
produces:
- ThreatDetected
consumes: []
---

<!-- Test fixture for scripts/lint_contracts.py. Format: contracts/README.md -->

# Detection Service (fixture)

Emits one ThreatDetected per sensor detection.

## 4. Messages

### Message: ThreatDetected

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `threat_id` | string | yes | `threat_id` |  |
| `detected_at` | string | yes | `detected_at` |  |
| `confidence` | number | yes | `confidence` |  |
| `threat_class` | string | yes | `threat_class` |  |
| `location.lat` | number | yes | `location.lat` |  |
| `location.lon` | number | yes | `location.lon` |  |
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
